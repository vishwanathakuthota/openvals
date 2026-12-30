"""Start an empty temporary Chroma server. Stop with Ctrl-C."""

import tempfile
from chromadb.config import Settings
from chromadb.server.fastapi import FastAPI
import uvicorn

if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as folder:
        server = FastAPI(
            Settings(
                is_persistent=True, persist_directory=folder, anonymized_telemetry=False
            )
        )
        uvicorn.run(server.app(), host="127.0.0.1", port=18064)
