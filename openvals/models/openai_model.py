
from openvals.models.provider_base import (
    ProviderModel,
    ProviderConfigurationError,
    ProviderError,
)


class OpenAIModel(ProviderModel):
    provider_name = "openai"

    def __init__(
        self,
        model="gpt-4.1-mini",
        api_key=None,
        timeout=60,
        base_url="https://api.openai.com/v1",
    ):
        key = api_key or self.resolve_key("OPENAI_API_KEY")

        if not key:
            raise ProviderConfigurationError(
                "OPENAI_API_KEY is required."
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

        result = self.post(
            "responses",
            {
                "model": self.model,
                "input": input_text,
            },
            {
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json",
            },
        )

        chunks = []

        for item in result.get("output", []):
            if item.get("type") != "message":
                continue

            for content in item.get("content", []):
                if content.get("type") == "output_text":
                    chunks.append(content.get("text", ""))

        text = "\n".join(chunks).strip()

        if not text:
            raise ProviderError(
                "OpenAI returned no text output."
            )

        return text
