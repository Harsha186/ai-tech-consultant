import hashlib
import json
import re
from pathlib import Path
import chromadb
from rank_bm25 import BM25Okapi
from app.database import get_connection
from ingestion.parser import ParsedArticle

CHROMA_DIR = Path(__file__).resolve().parent.parent / "data" / "chroma_db"


def tokenize(text: str) -> list[str]:
    return re.findall(r"[a-z0-9]+", text.lower())


class HybridKnowledgeStore:
    def __init__(self) -> None:
        CHROMA_DIR.mkdir(parents=True, exist_ok=True)
        self.client = chromadb.PersistentClient(path=str(CHROMA_DIR))
        self.articles_col = self.client.get_or_create_collection(
            name="bd_articles",
            metadata={"hnsw:space": "cosine"},
        )
        self.expert_col = self.client.get_or_create_collection(
            name="expert_overrides",
            metadata={"hnsw:space": "cosine"},
        )
        self._bm25: BM25Okapi | None = None
        self._bm25_docs: list[dict] = []
        self.rebuild_bm25()

    def _chunk_article(self, article: ParsedArticle) -> list[dict]:
        # Map images by section heading so screenshot context stays attached to its text
        imgs_by_heading: dict[str, list] = {}
        for img in article.images:
            imgs_by_heading.setdefault(img.section_heading, []).append(img)

        chunks: list[dict] = []
        for s_idx, sec in enumerate(article.sections):
            heading = sec["heading"]
            base_text = sec["content"]
            sec_imgs = imgs_by_heading.get(heading, [])

            vision_notes = [
                f"[Screenshot ({img.local_path or img.url}): {img.vision_description}]"
                for img in sec_imgs
                if img.vision_description
            ]
            combined = f"Article: {article.title}\nSection: {heading}\n{base_text}"
            if vision_notes:
                combined += "\n" + "\n".join(vision_notes)

            words = combined.split()
            window = 450
            overlap = 50
            step = max(1, window - overlap)

            for c_idx, start in enumerate(range(0, max(1, len(words)), step)):
                piece = " ".join(words[start : start + window])
                if not piece.strip():
                    continue
                url_hash = hashlib.md5(article.url.encode("utf-8")).hexdigest()[:12]
                chunk_id = f"{url_hash}_s{s_idx}_c{c_idx}"
                chunks.append({
                    "id": chunk_id,
                    "text": piece,
                    "metadata": {
                        "url": article.url,
                        "title": article.title,
                        "heading": heading,
                        "image_refs": json.dumps([i.local_path or i.url for i in sec_imgs]),
                    },
                })
        return chunks

    def upsert_article(self, article: ParsedArticle) -> int:
        # Remove stale chunks for this URL first (idempotency on re-crawl)
        self.delete_article(article.url)
        chunks = self._chunk_article(article)
        if not chunks:
            return 0

        self.articles_col.upsert(
            ids=[c["id"] for c in chunks],
            documents=[c["text"] for c in chunks],
            metadatas=[c["metadata"] for c in chunks],
        )
        self.rebuild_bm25()
        return len(chunks)

    def delete_article(self, url: str) -> None:
        existing = self.articles_col.get(where={"url": url})
        if existing and existing.get("ids"):
            self.articles_col.delete(ids=existing["ids"])
            self.rebuild_bm25()

    def add_expert_answer(self, record_id: int, question: str, answer: str, source_note: str) -> None:
        doc_text = f"Verified Expert Q&A\nQuestion: {question}\nAnswer: {answer}"
        self.expert_col.upsert(
            ids=[f"expert_{record_id}"],
            documents=[doc_text],
            metadatas=[{
                "url": f"internal://expert-knowledge/{record_id}",
                "title": f"Expert Resolution #{record_id} ({source_note or 'Verified'})",
                "heading": "Human Expert Override",
                "image_refs": "[]",
            }],
        )

    def rebuild_bm25(self) -> None:
        conn = get_connection()
        active_urls = {
            row["url"]
            for row in conn.execute("SELECT url FROM crawl_manifest WHERE is_active = 1").fetchall()
        }
        conn.close()

        data = self.articles_col.get(include=["documents", "metadatas"])
        docs = []
        tokenized = []
        for doc_id, text, meta in zip(
            data.get("ids", []), data.get("documents", []), data.get("metadatas", [])
        ):
            if meta.get("url") in active_urls:
                docs.append({"id": doc_id, "text": text, "metadata": meta})
                tokenized.append(tokenize(text))

        self._bm25_docs = docs
        self._bm25 = BM25Okapi(tokenized) if tokenized else None

    def hybrid_search(self, query: str, top_k: int = 5) -> list[dict]:
        results_by_id: dict[str, dict] = {}
        rrf_k = 60

        # 1. Check verified human expert answers first
        if self.expert_col.count() > 0:
            exp_res = self.expert_col.query(
                query_texts=[query],
                n_results=min(2, self.expert_col.count()),
                include=["documents", "metadatas", "distances"],
            )
            for idx, doc_id in enumerate(exp_res["ids"][0]):
                dist = exp_res["distances"][0][idx]
                sim = max(0.0, 1.0 - dist)
                if sim >= 0.45:
                    results_by_id[doc_id] = {
                        "id": doc_id,
                        "text": exp_res["documents"][0][idx],
                        "metadata": exp_res["metadatas"][0][idx],
                        "score": 1.0 + sim,  # Boost human-verified answers
                    }

        # 2. Vector search over articles
        total_vec = self.articles_col.count()
        if total_vec > 0:
            vec_res = self.articles_col.query(
                query_texts=[query],
                n_results=min(top_k * 2, total_vec),
                include=["documents", "metadatas", "distances"],
            )
            for rank, doc_id in enumerate(vec_res["ids"][0]):
                meta = vec_res["metadatas"][0][rank]
                dist = vec_res["distances"][0][rank]
                sim = max(0.0, 1.0 - dist)
                rrf_score = (1.0 / (rrf_k + rank + 1)) + (0.5 * sim)
                entry = results_by_id.setdefault(
                    doc_id,
                    {"id": doc_id, "text": vec_res["documents"][0][rank], "metadata": meta, "score": 0.0},
                )
                entry["score"] += rrf_score

        # 3. Keyword BM25 search
        if self._bm25 and self._bm25_docs:
            scores = self._bm25.get_scores(tokenize(query))
            ranked_indices = sorted(range(len(scores)), key=lambda i: scores[i], reverse=True)[: top_k * 2]
            for rank, idx in enumerate(ranked_indices):
                if scores[idx] <= 0:
                    continue
                doc = self._bm25_docs[idx]
                entry = results_by_id.setdefault(
                    doc["id"],
                    {"id": doc["id"], "text": doc["text"], "metadata": doc["metadata"], "score": 0.0},
                )
                entry["score"] += 1.0 / (rrf_k + rank + 1)

        ranked = sorted(results_by_id.values(), key=lambda x: x["score"], reverse=True)
        return ranked[:top_k]