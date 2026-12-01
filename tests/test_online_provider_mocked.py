import pytest
from unittest.mock import Mock, patch

from openvals.models.model_factory import load_model

@pytest.mark.parametrize(
    "identifier,env_var,response,expected",
    [
        (
            "openai:gpt-4.1-mini",
            "OPENAI_API_KEY",
            {
                "output": [
                    {
                        "type": "message",
                        "content": [
                            {
                                "type": "output_text",
                                "text": "The conclusion does not follow."
                            }
                        ],
                    }
                ]
            },
            "The conclusion does not follow.",
        ),
        (
            "anthropic:claude-sonnet-4-5",
            "ANTHROPIC_API_KEY",
            {
                "content": [
                    {
                        "type": "text",
                        "text": "The argument is invalid."
                    }
                ]
            },
            "The argument is invalid.",
        ),
        (
            "gemini:gemini-2.5-flash",
            "GEMINI_API_KEY",
            {
                "candidates": [
                    {
                        "content": {
                            "parts": [
                                {
                                    "text": "The converse is not necessarily true."
                                }
                            ]
                        }
                    }
                ]
            },
            "The converse is not necessarily true.",
        ),
    ],
)
def test_mocked_online_generation(
    monkeypatch, identifier, env_var, response, expected
):
    # Synthetic credentials are never sent to a real service.
    monkeypatch.setenv(env_var, "openvals-test-key")

    model = load_model(identifier)

    fake_response = Mock()
    fake_response.status_code = 200
    fake_response.ok = True
    fake_response.json.return_value = response
    fake_response.text = str(response)
    fake_response.raise_for_status.return_value = None

    # Fail immediately if the test attempts real network access.
    with patch(
        "requests.post",
        return_value=fake_response,
    ) as mock_post:
        output = model.generate(
            "Evaluate the validity of this argument."
        )

    assert output == expected
    mock_post.assert_called()
