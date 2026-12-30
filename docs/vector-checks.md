# Check local vector databases

Ordinary scan uses local evidence and the existing Ollama check. It sends no Chroma or Qdrant requests unless you explicitly supply a port. Only use ports for services you operate.

For the empty Chroma demo, install the existing rag extra and run in terminal one:

```sh
python3 examples/vector_local.py
```

In terminal two:

```sh
openvals scan --project . --chroma-port 18064 --output vector-check.json
```

Expect a responsive Chroma row and zero collections. Stop the temporary server with Ctrl-C. Use a new output filename on subsequent runs. For an existing local Qdrant service use:

```sh
openvals scan --project . --qdrant-port 6333
```

Both flags can be combined. The checks use HTTP GET on 127.0.0.1 with no proxies, redirects or credentials. They check the Chroma v2 heartbeat and default tenant/database collection count, or Qdrant service identity and the collections list. Qdrant names are discarded. Each network operation has a three-second timeout. Responses over 1 MiB are rejected. No embeddings or documents are requested.

Read vector_checks in the JSON snapshot for stage, status, elapsed milliseconds and count. A null count means unknown. A 401 or 403 can prevent identification. The scan continues even when a service fails. A successful metadata check cannot establish retrieval quality or write permission.

## Runtime storage

Benchmark reports now default to ~/.openvals/reports with charts beside the report in charts/. Set OPENVALS_HOME to change the runtime root. Existing explicit output paths are honored. RAG runs and project agent sessions stay project-local for discovery. Generated files and local configurations may contain private metadata. Use sanitized examples in documentation.

## Repeatable pre-release validation

With the Community rag extra installed and a local Docker engine running, execute:

```sh
python3 examples/validate_vectors.py both
```

Use chroma or qdrant instead of both for one engine. The script starts disposable servers on automatically assigned loopback ports. Docker may download qdrant/qdrant:v1.13.6. The test never targets configured application databases. It checks an empty server, inserts three synthetic 3D vectors in one cosine collection, verifies count and metadata, checks three nearby query vectors against expected first results, then verifies the populated database through the CLI JSON snapshot. It shuts down the temporary servers. A failure returns a nonzero exit status. The publishing job requires this check.

Only the test fixture creates collections and queries data. Normal scan remains read-only. Three controlled queries verify integration correctness, not production retrieval quality, index performance, tenant isolation or authenticated deployments.
