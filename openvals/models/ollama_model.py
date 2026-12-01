import requests
from openvals.models.provider_base import (
    ProviderModel,
    ProviderError,
)


class OllamaModel(ProviderModel):
    provider_name = "ollama"

    def __init__(
        self,
        model="llama2",
        base_url="http://localhost:11434",
        timeout=60,
    ):
        super().__init__(
            model=model,
            timeout=timeout,
            base_url=base_url,
        )

    def generate(self, input_text: str) -> str:
        if not isinstance(input_text, str):
            raise ValueError("Input must be a string.")

        result = self.post(
            "api/generate",
            {
                "model": self.model,
                "prompt": input_text,
                "stream": False,
            },
            {"Content-Type": "application/json"},
        )

        text = result.get("response", "").strip()

        if not text:
            raise ProviderError(
                "Ollama returned no text output."
            )

        return text
