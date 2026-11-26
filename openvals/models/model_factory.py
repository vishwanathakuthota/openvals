from dataclasses import dataclass
from dotenv import load_dotenv
from openvals.models.registry import (
    create_model,
    get_provider,
)

@dataclass(frozen=True)
class ModelSelection:
    provider: str
    model: str

    @property
    def identifier(self) -> str:
        return f"{self.provider}:{self.model}"

def parse_model_identifier(identifier: str) -> ModelSelection:
    if not isinstance(identifier, str) or not identifier.strip():
        raise ValueError("Model identifier cannot be empty.")

    identifier = identifier.strip()

    if ":" in identifier:
        provider, model = identifier.split(":", 1)
        provider = provider.strip().lower()
        model = model.strip()
    else:
        # Backward compatibility with existing Ollama commands
        provider = "ollama"
        model = identifier

    if not provider or not model:
        raise ValueError(
            "Expected model identifier in provider:model format."
        )

    if get_provider(provider) is None:
        raise ValueError(
            f"Unsupported provider: {provider}"
        )

    return ModelSelection(
        provider=provider,
        model=model,
    )

def load_model(identifier: str, **kwargs):
    """
    Instantiate a model from its provider-qualified identifier.

    Examples:
        ollama:llama3.2
        openai:gpt-4.1-mini
        anthropic:<model-id>
        gemini:gemini-2.5-flash
    """
    load_dotenv(override=False)

    selection = parse_model_identifier(identifier)

    return create_model(
        selection.provider,
        model=selection.model,
        **kwargs,
    )
