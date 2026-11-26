
import pytest

from openvals.models.base import BaseModel
from openvals.models.registry import (
    create_model,
    get_provider,
    list_providers,
)


def test_all_providers_registered():
    assert {
        "openai",
        "anthropic",
        "gemini",
        "ollama",
    }.issubset(set(list_providers()))


@pytest.mark.parametrize(
    "provider,kwargs",
    [
        ("openai", {
            "model": "test-model",
            "api_key": "test-key",
        }),
        ("anthropic", {
            "model": "test-model",
            "api_key": "test-key",
        }),
        ("gemini", {
            "model": "test-model",
            "api_key": "test-key",
        }),
        ("ollama", {
            "model": "test-model",
        }),
    ],
)
def test_provider_contract(provider, kwargs):
    model = create_model(provider, **kwargs)

    assert isinstance(model, BaseModel)
    assert model.provider() == provider
    assert model.model_name() == "test-model"
    assert callable(model.generate)


def test_unknown_provider():
    with pytest.raises(ValueError):
        create_model("unknown-provider")


def test_registry_lookup():
    assert get_provider("OPENAI") is not None
