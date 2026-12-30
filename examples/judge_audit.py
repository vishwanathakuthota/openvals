"""Synthetic demonstration only. No models or live services required."""

from openvals.diagnostics.rag_eval import CHECKS
from openvals.diagnostics.reliability import baseline, audit
import json


def demo():
    labels = {}
    reports = []
    docs = {"policy": "Returns accepted for 30 days."}
    for votes in [(True, True), (True, False)]:
        rows = []
        for answer, vote in zip(["30 days", "90 days"], votes):
            row = dict(
                question="How long are returns accepted?",
                answer=answer,
                reference="30 days",
                retrieved=["policy"],
            )
            baseline(row, docs)
            labels[row["case_id"]] = dict(
                faithful=answer == "30 days",
                grounded=answer == "30 days",
                relevant=True,
            )
            row.update({"demo_" + c: vote if c != "relevant" else True for c in CHECKS})
            rows.append(row)
        reports.append(
            dict(
                rows=rows,
                documents=docs,
                models={},
                roles=["embed", "generator", "demo"],
            )
        )
    return reports, labels


if __name__ == "__main__":
    print(json.dumps(audit(*demo()), indent=2))
