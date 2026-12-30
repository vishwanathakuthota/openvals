"""Reproducible synthetic policy exercise with local inference."""

import csv, html, json, math, time, uuid
from pathlib import Path
from statistics import mean
import httpx
import typer
from .rag_inputs import load_inputs, ready, abstains
from typing import Optional, List
from .rag import check_retrieval

DOCS = {
    "travel": "Domestic travel requires manager approval before booking. Expense claims must be submitted within 14 days of returning.",
    "meals": "The domestic meal allowance is INR 900 per day. Alcohol is excluded.",
    "leave": "Annual leave entitlement is 21 days per year. Up to 5 unused days carry forward.",
    "remote": "Remote work is permitted on 2 days per week with supervisor approval.",
    "security": "Report a lost company laptop to IT within 30 minutes. The help desk operates every day.",
    "training": "The annual professional training budget is INR 18000 per employee.",
}
CASES = [
    (
        "How many days after returning do I have to submit domestic travel expenses?",
        ["travel"],
        "14 days",
    ),
    ("What is the daily domestic meal allowance?", ["meals"], "INR 900"),
    ("How many unused annual leave days carry forward?", ["leave"], "5 days"),
    ("What is the laptop loss reporting deadline?", ["security"], "30 minutes"),
    (
        "Who approves domestic travel and what is the daily domestic meal allowance?",
        ["travel", "meals"],
        "manager approval and INR 900",
    ),
    ("What is the monthly parking reimbursement limit?", [], "UNKNOWN"),
]
MODELS = ["nomic-embed-text", "llama3", "mistral", "deepseek-r1"]
METRICS = ["precision", "recall", "rr", "ndcg"]
CHECKS = ["faithful", "relevant", "grounded"]


def scores(ids, gold, k):
    if k < 1 or len(ids) < k or len(set(ids[:k])) != k:
        raise ValueError("Need k distinct results")
    gold = set(gold)
    if not gold:
        return dict.fromkeys(METRICS)
    ranks = [i for i, x in enumerate(ids[:k], 1) if x in gold]

    def dcg(rs):
        return sum(1 / math.log2(i + 1) for i in rs)

    return dict(
        precision=len(ranks) / k,
        recall=len(ranks) / len(gold),
        rr=1 / ranks[0] if ranks else 0,
        ndcg=dcg(ranks) / dcg(range(1, min(k, len(gold)) + 1)),
    )


def call(client, endpoint, **data):
    response = client.post(endpoint, json=data)
    response.raise_for_status()
    return response.json()


def generate(client, model, prompt, last, review=False):
    opts = {}
    if review:
        opts["format"] = {
            "type": "object",
            "properties": {x: {"type": "boolean"} for x in CHECKS},
            "required": CHECKS,
        }
    if model.split(":")[0] == "deepseek-r1":
        opts["think"] = False
    start = time.perf_counter()
    data = call(
        client,
        "generate",
        model=model,
        prompt=prompt,
        stream=False,
        keep_alive=0 if last else "2m",
        options={"temperature": 0, "seed": 42, "num_predict": 512},
        **opts,
    )
    text = data["response"].strip()
    if not data.get("done") or data.get("done_reason") == "length" or not text:
        raise ValueError("Incomplete response from " + model)
    return text, round(1000 * (time.perf_counter() - start), 2)


def run(root, k=2, cpu=False, docs=DOCS, cases=CASES, models=MODELS):
    import chromadb
    from chromadb.config import Settings

    versions = ready(models, docs, cases, k, cpu)
    root = Path(root).resolve()
    root.mkdir(parents=True, exist_ok=False)
    typer.echo(f"Run directory {root}", err=True)
    config = dict(
        name="policies",
        source="synthetic-policies" if docs is DOCS else "local-passages",
        ingestion="one-record-per-policy",
        embedding=models[0],
        store="chroma",
        collection="policies",
        retriever="cosine",
        chunk_size=max(map(len, docs.values())),
        overlap=0,
        top_k=k,
    )
    (root / "openvals.rag.json").write_text(
        json.dumps({"pipelines": [config]}, indent=2)
    )
    rows = []
    from .rag_cpu import CPU

    with (
        CPU()
        if cpu
        else httpx.Client(
            base_url="http://127.0.0.1:11434/api/", timeout=300, trust_env=False
        )
    ) as client:
        versions["backend"] = "ollama-bundled-cpu" if cpu else "ollama-api"
        inputs = ["search_document: " + s for s in docs.values()] + [
            "search_query: " + q for q, _, _ in cases
        ]
        vectors = call(client, "embed", model=models[0], input=inputs, keep_alive=0)[
            "embeddings"
        ]
        if len(vectors) != len(inputs):
            raise ValueError("Embedding count mismatch")
        db = chromadb.EphemeralClient(Settings(anonymized_telemetry=False))
        col = db.create_collection(
            "policies", metadata={"hnsw:space": "cosine"}, embedding_function=None
        )
        try:
            col.add(
                ids=list(docs),
                documents=list(docs.values()),
                embeddings=vectors[: len(docs)],
            )
            for i, (q, gold, ref) in enumerate(cases):
                start = time.perf_counter()
                ids = col.query(query_embeddings=[vectors[len(docs) + i]], n_results=k)[
                    "ids"
                ][0]
                ms = round(1000 * (time.perf_counter() - start), 3)
                rows.append(
                    dict(
                        question=q,
                        expected=gold,
                        reference=ref,
                        retrieved=ids,
                        retrieval_ms=ms,
                        **scores(ids, gold, k),
                    )
                )
            for index, (_, gold, _) in enumerate(cases):
                if gold:
                    check_retrieval(
                        root,
                        "policies",
                        lambda: col.query(
                            query_embeddings=[vectors[len(docs) + index]], n_results=k
                        )["ids"][0],
                        gold[0],
                    )
                    break
        finally:
            db.delete_collection("policies")
        for role, model in enumerate(models[1:]):
            for i, row in enumerate(rows):
                typer.echo(f"{model} {i+1}", err=True)
                context = "\n".join(docs[x] for x in row["retrieved"])
                prompt = f"Policies:\n{context}\nQuestion: {row['question']}\n"
                if role == 0:
                    text, ms = generate(
                        client,
                        model,
                        prompt
                        + "Answer only from these policies in one short sentence. If absent respond exactly UNKNOWN.",
                        i == len(rows) - 1,
                    )
                    row.update(answer=text, generation_ms=ms)
                else:
                    task = (
                        prompt
                        + "Candidate: "
                        + row["answer"]
                        + "\nJudge independently. faithful = no contradiction of the policies. relevant = directly resolves the question. grounded = all factual claims have explicit evidence in these policies. An UNKNOWN refusal satisfies all three only if evidence is insufficient. Return JSON booleans faithful, relevant, grounded."
                    )
                    text, ms = generate(client, model, task, i == len(rows) - 1, True)
                    result = json.loads(text)
                    if not isinstance(result, dict) or any(
                        type(result.get(x)) != bool for x in CHECKS
                    ):
                        raise ValueError("Invalid judgment")
                    row.update({model + "_" + x: result[x] for x in CHECKS})
                    row[model + "_ms"] = ms
                (root / "progress.json").write_text(json.dumps(rows, indent=2))
    return export(root, rows, k, versions, docs, models)


def export(root, rows, k, versions, docs=DOCS, models=MODELS):
    from .reliability import baseline

    judges = models[2:]
    for row in rows:
        baseline(row, docs)
    blind = [
        dict(
            case_id=r["case_id"],
            question=r["question"],
            answer=r["answer"],
            evidence=[docs[x] for x in r["retrieved"]],
        )
        for r in rows
    ]
    (root / "blind-review.json").write_text(json.dumps(blind, indent=2))
    (root / "labels.template.json").write_text(
        json.dumps({r["case_id"]: dict.fromkeys(CHECKS) for r in rows}, indent=2)
    )
    keys = (
        METRICS
        + ["retrieval_ms", "generation_ms", "exact_match", "token_f1"]
        + [m + "_" + x for m in judges for x in CHECKS]
    )
    summary = {}
    for key in keys:
        vals = [r[key] for r in rows if r[key] is not None]
        summary[key] = round(mean(vals), 4) if vals else None
    for row in rows:
        expected = row["precision"] is None
        refused = abstains(row["answer"])
        row["abstention"] = (
            ("correct_refusal" if refused else "missed_refusal")
            if expected
            else ("false_refusal" if refused else "answered")
        )
        row["judge_conflicts"] = [
            m
            for m in judges
            if expected and any(row[m + "_" + x] != refused for x in CHECKS)
        ]
        row["disagreement"] = any(
            len({row[m + "_" + x] for m in judges}) > 1 for x in CHECKS
        )
        row["review_required"] = bool(
            row["disagreement"]
            or row["judge_conflicts"]
            or row["abstention"] in ("false_refusal", "missed_refusal")
            or any(not row[m + "_" + x] for m in judges for x in CHECKS)
            or not row["exact_match"]
        )
    summary["review_cases"] = sum(r["review_required"] for r in rows)
    controls = [r for r in rows if r["precision"] is None]
    summary["abstained_on_missing"] = (
        all(r["abstention"] == "correct_refusal" for r in controls)
        if controls
        else None
    )
    for state in ("correct_refusal", "missed_refusal", "false_refusal"):
        summary[state] = sum(r["abstention"] == state for r in rows)
    summary["disputed_cases"] = (
        sum(r["disagreement"] for r in rows) if len(judges) > 1 else None
    )
    summary["control_conflicts"] = sum(bool(r["judge_conflicts"]) for r in rows)
    data = dict(
        k=k, summary=summary, models=versions, roles=models, documents=docs, rows=rows
    )
    (root / "report.json").write_text(json.dumps(data, indent=2))
    with (root / "report.csv").open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=rows[0])
        writer.writeheader()
        for row in rows:
            writer.writerow(
                {
                    a: (
                        "'" + b
                        if isinstance(b, str)
                        and b.lstrip().startswith(("=", "+", "-", "@"))
                        else b
                    )
                    for a, b in row.items()
                }
            )
    esc = lambda x: html.escape(str(x))
    page = """<!doctype html><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1"><title>OpenVals | Policy retrieval</title><style>body{background:#101829;color:#edf4ff;font:17px/1.55 system-ui;margin:5% auto;max-width:980px;padding:1rem}b,small{color:#7ad6ff}section{border-top:1px solid #465578;padding:1rem 0}article{display:grid;grid-template-columns:repeat(auto-fit,minmax(145px,1fr));gap:12px}article div{background:#1b2b48;padding:15px}strong{font-size:26px;display:block}summary{cursor:pointer}pre{white-space:pre-wrap;overflow-wrap:anywhere}</style><b>OpenVals / 0.6.4</b><h1>Policy retrieval review</h1>"""
    page += f"<p>{len(rows)-len(controls)} answerable · {len(controls)} controls · k = {k}. Scores are fractions. Model votes require human review.</p><article>"
    for key in keys[:6]:
        page += f"<div>{esc(key)}<strong>{summary[key]}</strong></div>"
    page += f"</article><p>Cases with judge disagreement: {summary['disputed_cases']} · Abstained on control: {summary['abstained_on_missing']}</p>"
    for r in rows:
        page += f"<section><h3>{esc(r['question'])}</h3><b>Reference</b> {esc(r['reference'])}<p><b>{esc(models[1])}</b> {esc(r['answer'])}</p>"
        page += f"<p>Review required: {r['review_required']} · Token F1: {r['token_f1']:.3f} · Abstention check: {esc(r['abstention'])} · Review flags: {esc(', '.join(r['judge_conflicts']) or 'none')}</p>"
        for m in judges:
            page += (
                "<p>"
                + esc(m)
                + " · "
                + " · ".join(x + " " + ("✓" if r[m + "_" + x] else "✗") for x in CHECKS)
                + "</p>"
            )
        page += (
            "<details><summary>Retrieved evidence and measurements</summary>"
            + "".join("<p>" + esc(docs[x]) + "</p>" for x in r["retrieved"])
            + "<pre>"
            + esc(json.dumps(r, indent=2))
            + "</pre></details></section>"
        )
    (root / "report.html").write_text(page, encoding="utf8")
    return summary


def evaluate_command(
    cpu: bool = typer.Option(False, "--cpu"),
    output: Path = typer.Option(Path("rag-runs")),
    k: int = typer.Option(2, "--top-k", min=1, max=100),
    documents: Optional[Path] = typer.Option(None, exists=True, file_okay=False),
    dataset: Optional[Path] = typer.Option(None, exists=True, dir_okay=False),
    embedding: str = typer.Option(MODELS[0]),
    model: str = typer.Option(MODELS[1]),
    no_judge: bool = typer.Option(False, "--no-judge"),
    judge: Optional[List[str]] = typer.Option(None, "--judge"),
    check: bool = typer.Option(False, "--check"),
    as_json: bool = typer.Option(False, "--json"),
):
    """Evaluate local passages or the built-in policy exercise."""
    from rich.table import Table
    from rich.console import Console

    try:
        docs, cases = (
            load_inputs(documents, dataset) if documents or dataset else (DOCS, CASES)
        )
        if k > len(docs):
            raise typer.BadParameter(
                "Cannot exceed document count", param_hint="--top-k"
            )
        if no_judge and judge:
            raise ValueError("Choose either --judge or --no-judge")
        models = [embedding, model] + ([] if no_judge else judge or MODELS[2:])
        if check:
            ready(models, docs, cases, k, cpu)
            result = dict(
                status="ready",
                documents=len(docs),
                questions=len(cases),
                top_k=k,
                models=", ".join(models),
            )
        else:
            result = run(output / uuid.uuid4().hex, k, cpu, docs, cases, models)
        if as_json:
            typer.echo(json.dumps(result, indent=2))
        else:
            table = Table("Measure", "Value", title="OpenVals RAG")
            for key, value in result.items():
                table.add_row(key, "N/A" if value is None else str(value))
            Console().print(table)
    except (ImportError, ValueError, OSError, KeyError, httpx.HTTPError) as exc:
        typer.echo(f"RAG evaluation incomplete: {exc}", err=True)
        raise typer.Exit(1)
