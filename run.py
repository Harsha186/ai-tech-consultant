import subprocess
import sys
import time
import webbrowser
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def main():
    procs = [
        subprocess.Popen(
            [str(ROOT / "task1-knowledge-brain/.venv/Scripts/uvicorn.exe"), "app.main:app", "--port", "8001"],
            cwd=str(ROOT / "task1-knowledge-brain"),
        ),
        subprocess.Popen(
            ["npx.cmd", "tsx", "src/index.ts"],
            cwd=str(ROOT / "task2-inbox-agent"),
        ),
        subprocess.Popen(
            [str(ROOT / "task3-meeting-to-scope/.venv/Scripts/uvicorn.exe"), "app.main:app", "--port", "8003"],
            cwd=str(ROOT / "task3-meeting-to-scope"),
        ),
        subprocess.Popen(
            [sys.executable, "-m", "http.server", "8080"],
            cwd=str(ROOT / "ui"),
        ),
    ]
    time.sleep(3)
    print("All services started! Opening http://localhost:8080 ...")
    webbrowser.open("http://localhost:8080")
    try:
        for p in procs:
            p.wait()
    except KeyboardInterrupt:
        for p in procs:
            p.terminate()


if __name__ == "__main__":
    main()