# Discover RAG pipelines and check retrieval

OpenVals 0.6.3 adds local inventory for retrieval-augmented generation (RAG). It distinguishes installed libraries, declarations and results from a retrieval check. Only the SDK runs your supplied retrieval function. The scanner never opens a database or runs project code.

## Try a local collection

From a source checkout, activate a development environment with Python 3.12. Install the optional ChromaDB example dependency. The demo uses three synthetic FAQ documents and keyword vectors. No LLM or model download is needed.

```bash
python3 -m pip install ".[test]" "chromadb==0.6.3"
DEMO=$(mktemp -d)
python3 examples/rag_demo.py "$DEMO"
openvals rag --project "$DEMO"
openvals rag --project "$DEMO" -o "$DEMO/report.json"
openvals rag --project "$DEMO" --watch 5
```

Expect support, hit and rank 1. Stop watching with Ctrl+C. If a manifest exists, the demo creates a new subdirectory. Use the printed path across terminals. The in-memory collection closes with the demo. The recorded check remains and becomes stale after 120 seconds. Watch refreshes the evidence, without reissuing queries.

## Describe your pipeline

Create openvals.rag.json at the project root. Use non-sensitive labels only. Keep credentials and document contents out of this file.

```json
{
  "pipelines": [{
    "name": "support",
    "source": "product-faq",
    "ingestion": "daily-import",
    "embedding": "support-encoder",
    "store": "chroma",
    "collection": "faq",
    "retriever": "cosine",
    "reranker": "support-reranker",
    "top_k": 3,
    "chunk_size": 512,
    "overlap": 64
  }]
}
```

Use unique names with up to 64 letters, digits, underscores or hyphens. Use the same units for chunk size and overlap. Reranker is optional. Complete means all required metadata is present. The links describe declared stages, not observed data flow. Missing fields identify what to document next. A same-name RAG declaration in openvals.inventory.json takes lower priority.

## Check your own retriever

Pass a zero-argument callable returning a ranked list of string document IDs. Replace the sample list with the IDs returned by your own approved query. Apply your intended top-k cutoff in the callable.

```python
from openvals.diagnostics.rag import check_retrieval, discover

result = check_retrieval(".", "support", lambda: ["faq-2", "faq-1"], "faq-1")
print(result)  # hit at rank 2
print(discover(".")["pipelines"])
```

A hit means the expected ID occurred. A miss means it was absent. Error means the callback failed or returned invalid data. Unverified means no snapshot exists. Invalid means the record cannot be trusted. Inspect status explicitly for automated decisions. A failed retrieval does not set the scan exit code. A malformed or partially valid manifest returns 1 in single-run mode. Choose a new filename for each export.

Only the latest result per name is retained in .openvals/rag. It includes time, latency, status and rank. No document IDs, query text or exception details are stored by the monitor. Recheck after changing any configuration. A prior result remains associated by name until refreshed. Use one writer per pipeline and a trusted writable directory.

## Coverage and limits

The active Python environment is checked for chromadb, faiss-cpu, qdrant-client, pymilvus, weaviate-client and pgvector. File checks cover root chroma.sqlite3, chroma/chroma.sqlite3 and root *.faiss. Indicators alone never create pipeline records. The CLI does not automatically discover remote stores, embeddings or ingestion jobs. Retrieval evidence covers one query, not answer quality, grounding, production availability or a benchmark.

See [End-to-end policy evaluation](rag-evaluation.md) to measure retrieval and review generated answers.
