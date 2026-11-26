
from urllib.parse import quote

from openvals.models.provider_base import (
    ProviderModel,
    ProviderConfigurationError,
    ProviderError,
)


class GeminiModel(ProviderModel):
    provider_name = "gemini"

    def __init__(
        self,
        model="gemini-2.5-flash",
        api_key=None,
        timeout=60,
        base_url="https://generativelanguage.googleapis.com/v1beta",
    ):
        key = api_key or self.resolve_key(
            "GEMINI_API_KEY",
            "GOOGLE_API_KEY",
        )

        if not key:
            raise ProviderConfigurationError(
                "GEMINI_API_KEY or GOOGLE_API_KEY is required."
            )

        super().__init__(
            model=model,
            api_key=key,
            timeout=timeout,
            base_url=base_url,
        )

    def generate(self, input_text: str) -> str:
        if not isinstance(input_text, str):
            raise ValueError("Input must be a string.")

        model_id = quote(self.model, safe="")

        result = self.post(
            f"models/{model_id}:generateContent",
            {
                "contents": [
                    {
                        "parts": [
                            {"text": input_text}
                        ]
                    }
                ]
            },
            {
                "x-goog-api-key": self.api_key,
                "Content-Type": "application/json",
            },
        )

        chunks = []

        for candidate in result.get("candidates", []):
            for part in candidate.get(
                "content", {}
            ).get("parts", []):
                if "text" in part:
                    chunks.append(part["text"])

        text = "\n".join(chunks).strip()

        if not text:
            raise ProviderError(
                "Gemini returned no text output."
            )

        return text
