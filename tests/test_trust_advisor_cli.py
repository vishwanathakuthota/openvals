import pytest
from typer.testing import CliRunner

from openvals.cli.app import app


@pytest.mark.parametrize("option", ["--problem", "--file"])
def test_trust_advisor_profile(option, tmp_path):
    problem = "Answer customer questions about bank fees"
    value = problem
    if option == "--file":
        source = tmp_path / "problem.txt"
        source.write_text(problem, encoding="utf-8")
        value = str(source)

    result = CliRunner().invoke(app, ["trust-advisor", option, value])

    assert result.exit_code == 0, result.output
    assert "Use Case" in result.output
    assert "TRI Score" in result.output
    assert "Readiness" in result.output
