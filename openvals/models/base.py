from abc import ABC, abstractmethod

class BaseModel(ABC):

    @abstractmethod
    def generate(self, prompt: str) -> str:
        """Generate text from the supplied prompt."""
        raise NotImplementedError

    @abstractmethod
    def provider(self) -> str:
        """Return the provider identifier."""
        raise NotImplementedError

    @abstractmethod
    def model_name(self) -> str:
        """Return the model identifier."""
        raise NotImplementedError
