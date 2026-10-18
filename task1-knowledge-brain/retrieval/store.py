import os
from pathlib import Path
import chromadb
from chromadb.utils import embedding_functions

# Ensure data directory exists
DATA_DIR = Path(__file__).resolve().parent.parent / "data"
CHROMA_PATH = DATA_DIR / "chroma_db"
os.makedirs(CHROMA_PATH, exist_ok=True)

chroma_client = chromadb.PersistentClient(path=str(CHROMA_PATH))
default_ef = embedding_functions.DefaultEmbeddingFunction()

collection = chroma_client.get_or_create_collection(
    name="brilliant_directories_kb",
    embedding_function=default_ef
)

def add_article_to_store(url: str, title: str, text: str, image_descriptions: list = None):
    paragraphs = [p.strip() for p in text.split("\n\n") if len(p.strip()) > 30]
    
    docs = []
    metas = []
    ids = []
    
    url_slug = "".join([c if c.isalnum() else "_" for c in url[-40:]])
    
    for idx, para in enumerate(paragraphs):
        chunk_text = f"Article: {title}\nURL: {url}\n\nContent:\n{para}"
        if image_descriptions:
            chunk_text += f"\n\nScreenshot/UI Visual Details:\n" + "\n".join(image_descriptions)
            
        chunk_id = f"{url_slug}_{idx}"
        docs.append(chunk_text)
        metas.append({
            "title": title,
            "url": url,
            "chunk_index": idx
        })
        ids.append(chunk_id)
        
    if docs:
        collection.upsert(
            documents=docs,
            metadatas=metas,
            ids=ids
        )

def query_kb_store(query_text: str, n_results: int = 4):
    count = collection.count()
    if count == 0:
        return {"documents": [[]], "metadatas": [[]], "distances": [[]]}
    
    fetch_k = min(n_results, count)
    return collection.query(
        query_texts=[query_text],
        n_results=fetch_k
    )