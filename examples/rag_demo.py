"""Offline, synthetic retrieval using a real in-memory Chroma collection."""

import json
import sys
import tempfile
from pathlib import Path

import chromadb
from chromadb.config import Settings
from openvals.diagnostics.rag import check_retrieval, discover


def main(root):
    root = root.resolve()
    if (root / "openvals.rag.json").exists():
        root = Path(tempfile.mkdtemp(prefix="run-", dir=root))
    print("Demo directory", root, flush=True)
    root.mkdir(parents=True, exist_ok=True)
    manifest = root / "openvals.rag.json"
    config = dict(
        name="support",
        source="synthetic-faq",
        ingestion="one-record-per-document",
        embedding="keyword-counts",
        store="chroma",
        collection="support_faq",
        retriever="nearest-neighbor",
        top_k=1,
        chunk_size=32,
        overlap=0,
    )
    client = chromadb.EphemeralClient(Settings(anonymized_telemetry=False))
    collection = client.create_collection(config["collection"], embedding_function=None)
    documents = ["reset password", "request refund", "track shipment"]

    def vector(text):
        return [
            float(text.lower().split().count(word))
            for word in ("password", "refund", "shipment")
        ]

    collection.add(
        ids=["login", "billing", "delivery"],
        documents=documents,
        embeddings=[vector(d) for d in documents],
    )

    def retrieve():
        return collection.query(
            query_embeddings=[vector("request refund")], n_results=1
        )["ids"][0]

    with manifest.open("x") as f:
        json.dump({"pipelines": [config]}, f, indent=2)
    result = check_retrieval(root, "support", retrieve, "billing")
    print(json.dumps(discover(root), indent=2))
    if result["rank"] != 1:
        raise SystemExit("Retrieval check failed")


if __name__ == "__main__":
    main(
        Path(sys.argv[1])
        if len(sys.argv) > 1 and sys.argv[1].strip()
        else Path(tempfile.mkdtemp(prefix="ov-rag-"))
    )
