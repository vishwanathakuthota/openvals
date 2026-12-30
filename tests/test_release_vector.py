import httpx, pytest, runpy
from pathlib import Path
from openvals.diagnostics.vector_live import probe
from openvals.diagnostics.reliability import calibration, audit
from openvals.utils.paths import create_output_structure
from openvals.reporting.sample_report import generate_sample_report
from typer.testing import CliRunner
from openvals.cli.app import app

ROOT = Path(__file__).resolve().parents[1]


def test_chroma():
    def reply(r):
        assert r.method == "GET" and r.url.host == "127.0.0.1"
        return httpx.Response(
            200,
            json={"nanosecond heartbeat": 1} if r.url.path.endswith("heartbeat") else 0,
        )

    assert probe("chroma", 8000, httpx.MockTransport(reply))["collections"] == 0


def test_qdrant():
    def reply(r):
        return httpx.Response(
            200,
            json=(
                {"title": "qdrant - vector search engine", "version": "1"}
                if r.url.path == "/"
                else {"status": "ok", "result": {"collections": [{"name": "PRIVATE"}]}}
            ),
        )

    result = probe("qdrant", 6333, httpx.MockTransport(reply))
    assert result["collections"] == 1 and "PRIVATE" not in str(result)


@pytest.mark.parametrize(
    "code,state",
    [
        (401, "authentication required"),
        (403, "forbidden"),
        (302, "HTTP error"),
        (200, "unexpected response"),
    ],
)
def test_denied(code, state):
    def reply(r):
        return httpx.Response(
            code, headers={"location": "https://example.org"}, text="sensitive"
        )

    result = probe("chroma", 8000, httpx.MockTransport(reply))
    assert (
        not result["confirmed"]
        and result["status"] == state
        and "sensitive" not in str(result)
    )


def test_default(monkeypatch, tmp_path):
    from openvals.diagnostics import inventory, vector_live

    monkeypatch.setattr(
        inventory, "scan", lambda *a: dict(observations=[], checks={}, hardware=None)
    )
    monkeypatch.setattr(
        vector_live, "probe", lambda *a: pytest.fail("unexpected probe")
    )
    assert CliRunner().invoke(app, ["scan", "--project", str(tmp_path)]).exit_code == 0


def test_runtime(monkeypatch, tmp_path):
    monkeypatch.setenv("OPENVALS_HOME", str(tmp_path))
    assert create_output_structure() == tmp_path.resolve()
    generate_sample_report({})
    assert (tmp_path / "reports/sample_report.html").exists()
    assert (tmp_path / "sessions").is_dir()


def test_release():
    blocked = runpy.run_path(str(ROOT / "scripts/check_release.py"))["blocked"]
    assert blocked("openvals/reporting/outputs/charts/test.png")
    assert blocked("project/.openvals/agents/a.json")
    assert not blocked("openvals/reporting/assets/logo.png")


def test_calibration():
    data = calibration([(True, 0.75), (False, 0.25)])
    assert data["brier"] == 0.0625 and data["ece"] == 0.25
    reports, labels = runpy.run_path(str(ROOT / "examples/judge_audit.py"))["demo"]()
    probs = {key: {"demo": dict.fromkeys(label, 0.5)} for key, label in labels.items()}
    assert (
        audit(reports, labels, probs)["judges"]["demo"]["faithful"]["calibration"][
            "brier"
        ]
        == 0.25
    )
    with pytest.raises(ValueError):
        audit(reports, labels, {})


@pytest.mark.parametrize("p", [True, 1.2, -0.2, float("nan"), "0.8"])
def test_bad_probability(p):
    with pytest.raises(ValueError):
        calibration([(True, p)])
