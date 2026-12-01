
from openvals.models.provider_base import (
    ProviderModel,
    ProviderConfigurationError,
    ProviderError,
)


class AnthropicModel(ProviderModel):
    provider_name = "anthropic"

    def __init__(
        self,
        model,
        api_key=None,
        timeout=60,
        max_tokens=1024,
        base_url="https://api.anthropic.com/v1",
    ):
        key = api_key or self.resolve_key(
            "ANTHROPIC_API_KEY"
        )

        if not key:
            raise ProviderConfigurationError(
                "ANTHROPIC_API_KEY is required."
            )

        if max_tokens <= 0:
            raise ProviderConfigurationError(
                "max_tokens must be positive."
            )

        super().__init__(
            model=model,
            api_key=key,
            timeout=timeout,
            base_url=base_url,
        )

        self.max_tokens = max_tokens

    def generate(self, input_text: str) -> str:
        if not isinstance(input_text, str):
            raise ValueError("Input must be a string.")

        result = self.post(
            "messages",
            {
                "model": self.model,
                "max_tokens": self.max_tokens,
                "messages": [
                    {
                        "role": "user",
                        "content": input_text,
                    }
                ],
            },
            {
                "x-api-key": self.api_key,
                "anthropic-version": "2023-06-01",
                "Content-Type": "application/json",
            },
        )

        text = "\n".join(
            item.get("text", "")
            for item in result.get("content", [])
            if item.get("type") == "text"
        ).strip()

        if not text:
            raise ProviderError(
                "Anthropic returned no text output."
            )

        return text
