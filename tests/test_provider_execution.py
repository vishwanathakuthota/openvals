
from unittest.mock import Mock, patch

import pytest

from openvals.models.openai_model import OpenAIModel
from openvals.models.anthropic_model import AnthropicModel
from openvals.models.gemini_model import GeminiModel

from openvals.models.provider_base import (
    ProviderAuthenticationError,
    ProviderRateLimitError,
    ProviderConfigurationError,
    ProviderError,
)


def mock_response(payload, status=200):
    response = Mock()
    response.status_code = status
    response.ok = 200 <= status < 300
    response.json.return_value = payload
    return response


@patch("openvals.models.provider_base.requests.post")
def test_openai_generation(mock_post):
    mock_post.return_value = mock_response({
        "output": [
            {
                "type": "message",
                "content": [
                    {
                        "type": "output_text",
                        "text": "OpenVals validated.",
                    }
                ],
            }
        ]
    })

    model = OpenAIModel(
        model="test-model",
        api_key="test-key",
    )

    assert model.generate("Hello") == "OpenVals validated."
    assert mock_post.call_args.kwargs["timeout"] == 60


@patch("openvals.models.provider_base.requests.post")
def test_anthropic_generation(mock_post):
    mock_post.return_value = mock_response({
        "content": [
            {
                "type": "text",
                "text": "Reliable result.",
            }
        ]
    })

    model = AnthropicModel(
        model="test-model",
        api_key="test-key",
    )

    assert model.generate("Hello") == "Reliable result."


@patch("openvals.models.provider_base.requests.post")
def test_gemini_generation(mock_post):
    mock_post.return_value = mock_response({
        "candidates": [
            {
                "content": {
                    "parts": [
                        {"text": "Trust verified."}
                    ]
                }
            }
        ]
    })

    model = GeminiModel(
        model="test-model",
        api_key="test-key",
    )

    assert model.generate("Hello") == "Trust verified."


@pytest.mark.parametrize(
    "model_class,kwargs",
    [
        (OpenAIModel, {}),
        (AnthropicModel, {"model": "test-model"}),
        (GeminiModel, {}),
    ],
)
def test_missing_credentials(
    monkeypatch,
    model_class,
    kwargs,
):
    for key in (
        "OPENAI_API_KEY",
        "ANTHROPIC_API_KEY",
        "GEMINI_API_KEY",
        "GOOGLE_API_KEY",
    ):
        monkeypatch.delenv(key, raising=False)

    with pytest.raises(ProviderConfigurationError):
        model_class(**kwargs)


@patch("openvals.models.provider_base.requests.post")
def test_authentication_failure(mock_post):
    mock_post.return_value = mock_response({}, 401)

    model = OpenAIModel(
        model="test-model",
        api_key="test-key",
    )

    with pytest.raises(ProviderAuthenticationError):
        model.generate("Hello")


@patch("openvals.models.provider_base.requests.post")
def test_rate_limit(mock_post):
    mock_post.return_value = mock_response({}, 429)

    model = OpenAIModel(
        model="test-model",
        api_key="test-key",
    )

    with pytest.raises(ProviderRateLimitError):
        model.generate("Hello")


@patch("openvals.models.provider_base.requests.post")
def test_empty_response(mock_post):
    mock_post.return_value = mock_response({"output": []})

    model = OpenAIModel(
        model="test-model",
        api_key="test-key",
    )

    with pytest.raises(ProviderError):
        model.generate("Hello")
