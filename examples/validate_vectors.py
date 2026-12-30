"""Disposable local integration tests for the OpenVals vector scanner."""

import argparse
import json
import subprocess
import sys
import time
import uuid
from contextlib import contextmanager
import tempfile
from pathlib import Path

import httpx
from openvals.diagnostics.vector_live import probe

IMAGE = "qdrant/qdrant:v1.13.6"
VECTORS = [[1.0, 0.0, 0.0], [0.0, 1.0, 0.0], [0.0, 0.0, 1.0]]
QUERIES = [[0.9, 0.1, 0.0], [0.0, 0.9, 0.1], [0.1, 0.0, 0.9]]
NAME = "openvals_validation"
BASE = "/api/v2/tenants/default_tenant/databases/default_database/collections"


def check(ok, message):
    if not ok:
        raise RuntimeError(message)


@contextmanager
def local(engine):
    if engine == "chroma":
        import socket, uvicorn
        from chromadb.config import Settings
        from chromadb.server.fastapi import FastAPI
        from threading import Thread

        with tempfile.TemporaryDirectory() as folder, socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            app = FastAPI(
                Settings(
                    is_persistent=True,
                    persist_directory=folder,
                    anonymized_telemetry=False,
                )
            )
            server = uvicorn.Server(uvicorn.Config(app.app(), log_level="error"))
            thread = Thread(target=server.run, kwargs={"sockets": [sock]}, daemon=True)
            thread.start()
            try:
                yield sock.getsockname()[1]
            finally:
                server.should_exit = True
                thread.join(10)
                check(not thread.is_alive(), "Chroma did not shut down")
    else:
        cid = subprocess.check_output(
            [
                "docker",
                "run",
                "--rm",
                "-d",
                "--name",
                "ov-check-" + uuid.uuid4().hex,
                "-e",
                "QDRANT__TELEMETRY_DISABLED=true",
                "-p",
                "127.0.0.1::6333",
                IMAGE,
            ],
            text=True,
        ).strip()
        try:
            address = subprocess.check_output(
                ["docker", "port", cid, "6333/tcp"], text=True
            ).strip()
            check(address.startswith("127.0.0.1:"), "Unexpected Docker binding")
            yield int(address.split(":")[1])
        finally:
            subprocess.run(
                ["docker", "stop", "-t", "5", cid],
                check=True,
                stdout=subprocess.DEVNULL,
            )


def request(client, method, path, body=None):
    r = client.request(method, path, json=body)
    r.raise_for_status()
    return r.json()


def chroma(c):
    item = request(c, "POST", BASE, dict(name=NAME, metadata={"hnsw:space": "cosine"}))
    path = BASE + "/" + item["id"]
    request(c, "POST", path + "/add", dict(ids=["1", "2", "3"], embeddings=VECTORS))
    info = request(c, "GET", BASE + "/" + NAME)
    check(info["metadata"]["hnsw:space"] == "cosine", "Unexpected distance")
    check(request(c, "GET", path + "/count") == 3, "Wrong Chroma count")
    result = request(
        c,
        "POST",
        path + "/query",
        dict(query_embeddings=QUERIES, n_results=1, include=["distances"]),
    )
    return result["ids"], info.get("dimension")


def qdrant(c):
    path = "/collections/" + NAME
    request(c, "PUT", path, dict(vectors=dict(size=3, distance="Cosine")))
    request(
        c,
        "PUT",
        path + "/points?wait=true",
        dict(points=[dict(id=i + 1, vector=v) for i, v in enumerate(VECTORS)]),
    )
    info = request(c, "GET", path)["result"]
    spec = info["config"]["params"]["vectors"]
    check(spec["distance"] == "Cosine", "Unexpected distance")
    check(
        request(c, "POST", path + "/points/count", dict(exact=True))["result"]["count"]
        == 3,
        "Wrong Qdrant count",
    )
    hits = []
    for v in QUERIES:
        result = request(
            c,
            "POST",
            path + "/points/query",
            dict(query=v, limit=1, with_payload=False, with_vector=False),
        )
        hits.append([str(p["id"]) for p in result["result"]["points"]])
    return hits, spec["size"]


def scan_cli(engine, port):
    with tempfile.TemporaryDirectory() as directory:
        target = Path(directory) / "scan.json"
        subprocess.run(
            [
                sys.executable,
                "-c",
                "from openvals.cli.app import main; main()",
                "scan",
                "--project",
                directory,
                "--" + engine + "-port",
                str(port),
                "--output",
                str(target),
            ],
            check=True,
            stdout=subprocess.DEVNULL,
            timeout=120,
        )
        snapshot = json.loads(target.read_text())
        check(
            any(
                r["kind"] == "vector_store"
                and r["name"] == engine
                and r["state"] == "responsive"
                for r in snapshot["observations"]
            ),
            "Missing live scan observation",
        )
        return snapshot["vector_checks"][0]


def validate(engine):
    with local(engine) as port:
        for _ in range(100):
            initial = probe(engine, port)
            if initial["status"] == "responsive":
                break
            time.sleep(0.2)
        check(initial["collections"] == 0, f"Initial probe failed: {initial}")
        with httpx.Client(
            base_url=f"http://127.0.0.1:{port}", trust_env=False, timeout=10
        ) as client:
            ids, dimension = (chroma if engine == "chroma" else qdrant)(client)
        check(ids == [["1"], ["2"], ["3"]], "Incorrect top-1 results")
        check(dimension == 3, f"Incorrect dimension {dimension}")
        final = scan_cli(engine, port)
        check(final["collections"] == 1, f"Populated probe failed: {final}")
        print(
            json.dumps(
                dict(
                    engine=engine,
                    initial=initial,
                    final=final,
                    records=3,
                    dimension=dimension,
                    distance="cosine",
                    top1_hits=3,
                    queries=3,
                )
            ),
            flush=True,
        )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("engine", choices=["chroma", "qdrant", "both"])
    args = parser.parse_args()
    for engine in ["chroma", "qdrant"] if args.engine == "both" else [args.engine]:
        validate(engine)
