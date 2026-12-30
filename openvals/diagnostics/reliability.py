"""Reference comparisons and independent, per-criterion judge audits."""

from collections import Counter
from pathlib import Path
from statistics import mean
import hashlib, json, re, typer


def baseline(row, docs):
    def tokens(s):
        return re.findall(r"\w+", s.casefold())

    a, b = tokens(row["answer"]), tokens(row["reference"])
    row["exact_match"] = bool(b) and a == b
    row["token_f1"] = (
        2 * sum((Counter(a) & Counter(b)).values()) / max(1, len(a) + len(b))
    )
    row["case_id"] = hashlib.sha256(
        json.dumps(
            [row.get(k) for k in ("question", "reference", "answer", "retrieved")]
            + [[docs[x] for x in row["retrieved"]]],
            sort_keys=True,
        ).encode()
    ).hexdigest()


def metrics(pairs):
    n = len(pairs)
    p = sum(x for x, y in pairs)
    q = sum(y for x, y in pairs)
    fa = sum(not x and y for x, y in pairs)
    fr = sum(x and not y for x, y in pairs)
    chance = p * q + (n - p) * (n - q)
    return dict(
        n=n,
        positive=p,
        false_accepts=fa,
        false_rejects=fr,
        false_accept_rate=fa / (n - p) if n > p else None,
        false_reject_rate=fr / p if p else None,
        agreement=1 - (fa + fr) / n,
        kappa=1 - n * (fa + fr) / (n * n - chance) if chance < n * n else None,
    )


def calibration(pairs):
    """Score probabilities of a positive human label in ten fixed bins."""
    bins = [[] for _ in range(10)]
    for y, p in pairs:
        if type(p) not in (float, int) or not 0 <= p <= 1:
            raise ValueError("Expected numeric probabilities from 0 to 1")
        bins[min(9, int(p * 10))].append((y, p))
    points = [
        dict(
            bin=i,
            n=len(b),
            predicted=mean(p for y, p in b),
            observed=mean(y for y, p in b),
        )
        for i, b in enumerate(bins)
        if b
    ]
    return dict(
        brier=mean((p - y) ** 2 for y, p in pairs),
        ece=sum(r["n"] * abs(r["predicted"] - r["observed"]) for r in points)
        / len(pairs),
        bins=points,
    )


def audit(reports, labels, probabilities=None):
    from .rag_eval import CHECKS

    judges = reports[0]["roles"][2:]
    if not judges or not labels or not isinstance(labels, dict):
        raise ValueError("Need judges and independent labels")
    if probabilities is not None:
        if not isinstance(probabilities, dict) or set(probabilities) != set(labels):
            raise ValueError("Probabilities must cover the same case IDs as labels")
        for entry in probabilities.values():
            if (
                not isinstance(entry, dict)
                or set(entry) != set(judges)
                or any(
                    not isinstance(v, dict) or set(v) != set(CHECKS)
                    for v in entry.values()
                )
            ):
                raise ValueError("Expected probabilities per judge and criterion")
    runs = []
    for report in reports:
        for row in report["rows"]:
            verified = row.copy()
            baseline(verified, report["documents"])
            if verified["case_id"] != row["case_id"]:
                raise ValueError("Case content changed")
        rows = {r["case_id"]: r for r in report["rows"]}
        if (
            len(rows) != len(report["rows"])
            or set(rows) != set(labels)
            or report["roles"] != reports[0]["roles"]
            or report["models"] != reports[0]["models"]
        ):
            raise ValueError("Require unique matching cases, roles and model versions")
        runs.append(rows)
    result = {}
    for j in judges:
        result[j] = {}
        for c in CHECKS:
            pairs = []
            stable = []
            for key, h in labels.items():
                votes = [run[key][j + "_" + c] for run in runs]
                if any(type(v) != bool for v in votes + [h[c]]):
                    raise ValueError("Labels and votes must be Boolean")
                pairs.append((h[c], votes[0]))
                stable.append(len(set(votes)) == 1)
            result[j][c] = dict(
                **metrics(pairs),
                repeat_agreement=mean(stable) if len(runs) > 1 else None,
            )
            if probabilities is not None:
                result[j][c]["calibration"] = calibration(
                    [(labels[key][c], probabilities[key][j][c]) for key in labels]
                )
    return dict(cases=len(labels), runs=len(runs), judges=result)


def audit_command(
    report: list[Path] = typer.Option(..., "--report", exists=True, dir_okay=False),
    probabilities: Path = typer.Option(
        None, "--probabilities", exists=True, dir_okay=False
    ),
    labels: Path = typer.Option(..., "--labels", exists=True, dir_okay=False),
):
    """Compare judge votes with independent Boolean labels."""
    try:
        result = audit(
            [json.loads(p.read_text()) for p in report],
            json.loads(labels.read_text()),
            json.loads(probabilities.read_text()) if probabilities else None,
        )
    except (ValueError, KeyError, TypeError, IndexError, OSError) as exc:
        raise typer.BadParameter(f"Invalid audit input: {exc}") from exc
    typer.echo(json.dumps(result, indent=2))
