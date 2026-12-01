from openvals.models.openai_model import OpenAIModel
from openvals.models.anthropic_model import AnthropicModel
from openvals.models.gemini_model import GeminiModel
from openvals.models.ollama_model import OllamaModel


MODEL_REGISTRY = {}

def register_model(provider, model_class):
    MODEL_REGISTRY[provider.lower()] = model_class

def get_provider(provider):
    return MODEL_REGISTRY.get(provider.lower())

def list_providers():
    return list(MODEL_REGISTRY.keys())

def create_model(provider, **kwargs):
    model_class = get_provider(provider)

    if model_class is None:
        raise ValueError(
            f"Unsupported AI provider: {provider}"
        )

    return model_class(**kwargs)

register_model("openai", OpenAIModel)
register_model("anthropic", AnthropicModel)
register_model("gemini", GeminiModel)
register_model("ollama", OllamaModel)
