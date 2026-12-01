
import pytest

from openvals.models.base import BaseModel
from openvals.models.model_factory import (
    parse_model_identifier,
    load_model,
)

@pytest.mark.parametrize(
    "identifier,expected",
    [
        ("llama3.2", ("ollama", "llama3.2")),
        ("ollama:llama3.2", ("ollama", "llama3.2")),
        (
            "openai:gpt-4.1-mini",
            ("openai", "gpt-4.1-mini"),
        ),
        (
            "anthropic:claude-sonnet-4-5",
            ("anthropic", "claude-sonnet-4-5"),
        ),
        (
            "gemini:gemini-2.5-flash",
            ("gemini", "gemini-2.5-flash"),
        ),
    ],
)
def test_parse_model_identifier(identifier, expected):
    selection = parse_model_identifier(identifier)

    assert selection.provider == expected[0]
    assert selection.model == expected[1]
    assert selection.identifier == f"{expected[0]}:{expected[1]}"


@pytest.mark.parametrize(
    "identifier",
    [
        "",
        "openai:",
        "unknown:model",
        "  ",
    ],
)
def test_invalid_model_identifier(identifier):
    with pytest.raises(ValueError):
        parse_model_identifier(identifier)


def test_load_ollama_model():
    model = load_model("ollama:llama3.2")

    assert isinstance(model, BaseModel)
    assert model.provider() == "ollama"
    assert model.model_name() == "llama3.2"


def test_load_openai_model(monkeypatch):
    monkeypatch.setenv(
        "OPENAI_API_KEY",
        "test-key",
    )

    model = load_model(
        "openai:gpt-4.1-mini"
    )

    assert isinstance(model, BaseModel)
    assert model.provider() == "openai"
    assert model.model_name() == "gpt-4.1-mini"
