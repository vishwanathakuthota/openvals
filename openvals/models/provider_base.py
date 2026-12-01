import os
from typing import Optional

import requests

from openvals.models.base import BaseModel


# ============================================================
# Provider Exceptions
# ============================================================

class ProviderError(RuntimeError):
    """A provider request failed."""


class ProviderConfigurationError(ProviderError):
    """A provider is missing required configuration."""


class ProviderAuthenticationError(ProviderError):
    """A provider rejected authentication or authorization."""


class ProviderRateLimitError(ProviderError):
    """A provider rate limit was reached."""


# ============================================================
# Universal Provider Model
# ============================================================

class ProviderModel(BaseModel):
    """
    Base implementation shared by all OpenVals providers.

    Concrete adapters must implement generate().
    """

    provider_name = "unknown"

    def __init__(
        self,
        model: str,
        api_key: Optional[str] = None,
        timeout: float = 60,
        base_url: str = "",
    ):
        if not isinstance(model, str) or not model.strip():
            raise ProviderConfigurationError(
                "A valid model identifier is required."
            )

        if not isinstance(timeout, (int, float)) or timeout <= 0:
            raise ProviderConfigurationError(
                "Timeout must be a positive number."
            )

        self.model = model.strip()
        self.api_key = api_key
        self.timeout = timeout
        self.base_url = base_url.rstrip("/")

    # --------------------------------------------------------
    # BaseModel Interface
    # --------------------------------------------------------

    def provider(self) -> str:
        """Return the provider identifier."""
        return self.provider_name

    def model_name(self) -> str:
        """Return the configured model identifier."""
        return self.model

    # --------------------------------------------------------
    # Credential Resolution
    # --------------------------------------------------------

    @staticmethod
    def resolve_key(*environment_variables: str) -> Optional[str]:
        """
        Resolve an API key from environment variables.

        Never log or print credential values.
        """
        for name in environment_variables:
            value = os.getenv(name)

            if value and value.strip():
                return value.strip()

        return None

    # --------------------------------------------------------
    # HTTP Request Handling
    # --------------------------------------------------------

    def post(
        self,
        endpoint: str,
        payload: dict,
        headers: dict,
    ) -> dict:
        """
        Send a JSON POST request to the configured provider.

        Raises:
            ProviderAuthenticationError
            ProviderRateLimitError
            ProviderError
        """
        if not self.base_url:
            raise ProviderConfigurationError(
                f"{self.provider_name} base URL is not configured."
            )

        url = (
            f"{self.base_url}/"
            f"{endpoint.lstrip('/')}"
        )

        try:
            response = requests.post(
                url,
                json=payload,
                headers=headers,
                timeout=self.timeout,
            )

        except requests.Timeout as exc:
            raise ProviderError(
                f"{self.provider_name} request timed out."
            ) from exc

        except requests.RequestException as exc:
            raise ProviderError(
                f"{self.provider_name} connection failed: "
                f"{type(exc).__name__}"
            ) from exc

        if response.status_code in (401, 403):
            raise ProviderAuthenticationError(
                f"{self.provider_name} authentication "
                f"or authorization failed "
                f"(HTTP {response.status_code})."
            )

        if response.status_code == 429:
            raise ProviderRateLimitError(
                f"{self.provider_name} rate limit exceeded."
            )

        if not response.ok:
            raise ProviderError(
                f"{self.provider_name} request failed "
                f"(HTTP {response.status_code})."
            )

        try:
            result = response.json()

        except ValueError as exc:
            raise ProviderError(
                f"{self.provider_name} returned invalid JSON."
            ) from exc

        if not isinstance(result, dict):
            raise ProviderError(
                f"{self.provider_name} returned an unexpected "
                f"JSON response structure."
            )

        return result

    # --------------------------------------------------------
    # Provider Execution Contract
    # --------------------------------------------------------

    def generate(self, input_text: str) -> str:
        """
        Generate text using a provider-specific implementation.

        Must be overridden by concrete adapters.
        """
        raise NotImplementedError(
            f"{self.provider_name} must implement generate()."
        )
