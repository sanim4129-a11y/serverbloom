import os
import logging
from typing import Dict, Any
from dotenv import load_dotenv

logger = logging.getLogger(__name__)
load_dotenv()

class LLMService:
    """Service for managing LLM connections and dependencies including Google Gemini"""

    VALID_GEMINI_MODELS = {
        "gemini/gemini-2.5-flash",
        "gemini/gemini-2.5-pro",
        "gemini-1.5-pro"
    }

    def __init__(self):
        self.available_providers = self._detect_providers()

    def _detect_providers(self) -> Dict[str, bool]:
        """Detect available LLM providers"""
        providers = {
            "openai": False,
            "anthropic": False,
            "ollama": False,
            "huggingface": False,
            "google": False
        }

        try:
            import langchain_openai
            providers["openai"] = True
        except ImportError:
            pass

        try:
            import langchain_anthropic
            providers["anthropic"] = True
        except ImportError:
            pass

        try:
            import langchain_community
            providers["ollama"] = True
        except ImportError:
            pass

        try:
            import transformers
            providers["huggingface"] = True
        except ImportError:
            pass

        try:
            import langchain_google_genai
            if os.getenv("GOOGLE_API_KEY"):
                providers["google"] = True
        except ImportError:
            pass

        return providers

    def check_dependencies(self) -> Dict[str, Any]:
        """Check required dependencies"""
        dependencies = {
            "fastapi": False,
            "uvicorn": False,
            "crewai": False,
            "langchain_openai": False,
            "langchain_anthropic": False,
            "langchain_community": False,
            "langchain_google_genai": False,
            "openai": False,
            "google_generativeai": False,
            "python_dotenv": False,
            "ftplib": True
        }

        for pkg in dependencies.keys():
            try:
                __import__(pkg)
                dependencies[pkg] = True
            except ImportError:
                if pkg != "ftplib":  # built-in
                    dependencies[pkg] = False

        all_available = all(dependencies.values())
        return {
            "dependencies": dependencies,
            "all_available": all_available,
            "llm_providers": self.available_providers
        }

    def get_llm(self, provider: str, model: str, **kwargs):
        """Get LLM instance for a provider"""
        provider = provider.lower()

        if provider == "openai" and self.available_providers["openai"]:
            from langchain_openai import ChatOpenAI
            return ChatOpenAI(
                model=model,
                temperature=kwargs.get("temperature", 0.1),
                max_tokens=kwargs.get("max_tokens", 4000)
            )

        elif provider == "anthropic" and self.available_providers["anthropic"]:
            from langchain_anthropic import ChatAnthropic
            return ChatAnthropic(
                model=model,
                temperature=kwargs.get("temperature", 0.1),
                max_tokens=kwargs.get("max_tokens", 4000)
            )

        elif provider == "ollama" and self.available_providers["ollama"]:
            from langchain_community.chat_models import ChatOllama
            return ChatOllama(
                model=model,
                temperature=kwargs.get("temperature", 0.1)
            )

        elif provider == "google" and self.available_providers["google"]:
            return self._get_gemini_llm(model, **kwargs)

        else:
            return self._get_fallback_llm(provider, model, **kwargs)

    def _get_gemini_llm(self, model: str, **kwargs):
        """Return a correct LangChain Gemini instance"""
        try:
            from langchain_google_genai import ChatGoogleGenerativeAI

            if model not in self.VALID_GEMINI_MODELS:
                raise ValueError(
                    f"Invalid Gemini model '{model}'. Must be one of {self.VALID_GEMINI_MODELS}"
                )

            return ChatGoogleGenerativeAI(
                model=model,
                google_api_key=os.getenv("GOOGLE_API_KEY"),
                temperature=kwargs.get("temperature", 0.1),
                max_output_tokens=kwargs.get("max_tokens", 4000)
            )

        except Exception as e:
            raise ValueError(f"Failed to initialize Gemini LLM: {e}")

    def _get_fallback_llm(self, provider: str, model: str, **kwargs):
        """Fallback LLM logic if provider not available"""
        if self.available_providers["openai"]:
            from langchain_openai import ChatOpenAI
            return ChatOpenAI(
                model="gpt-4",
                temperature=kwargs.get("temperature", 0.1),
                max_tokens=kwargs.get("max_tokens", 4000)
            )
        elif self.available_providers["google"]:
            return self._get_gemini_llm("gemini/gemini-2.5-flash", **kwargs)
        elif self.available_providers["anthropic"]:
            from langchain_anthropic import ChatAnthropic
            return ChatAnthropic(
                model="claude-3-sonnet-20240229",
                temperature=kwargs.get("temperature", 0.1),
                max_tokens=kwargs.get("max_tokens", 4000)
            )
        else:
            raise ValueError(
                f"No LLM providers available for '{provider}'. "
                "Install dependencies and set API keys."
            )

    def get_available_models(self, provider: str) -> list:
        """Return supported models for a provider"""
        provider_models = {
            "openai": ["gpt-4", "gpt-4-turbo-preview", "gpt-3.5-turbo"],
            "anthropic": ["claude-3-opus-20240229", "claude-3-sonnet-20240229", "claude-3-haiku-20240307"],
            "google": list(self.VALID_GEMINI_MODELS),
            "ollama": ["llama2", "mistral", "codellama"]
        }
        return provider_models.get(provider.lower(), [])

    def validate_provider_config(self, provider: str) -> Dict[str, Any]:
        """Validate provider availability and API keys"""
        provider = provider.lower()
        result = {"provider": provider, "available": False, "models": [], "error": None}

        if provider == "openai":
            result["available"] = self.available_providers["openai"]
            result["models"] = self.get_available_models("openai")
            if not os.getenv("OPENAI_API_KEY"):
                result["error"] = "OPENAI_API_KEY not set"

        elif provider == "anthropic":
            result["available"] = self.available_providers["anthropic"]
            result["models"] = self.get_available_models("anthropic")
            if not os.getenv("ANTHROPIC_API_KEY"):
                result["error"] = "ANTHROPIC_API_KEY not set"

        elif provider == "google":
            result["available"] = self.available_providers["google"]
            result["models"] = self.get_available_models("google")
            if not os.getenv("GOOGLE_API_KEY"):
                result["error"] = "GOOGLE_API_KEY not set"

        elif provider == "ollama":
            result["available"] = self.available_providers["ollama"]
            result["models"] = self.get_available_models("ollama")

        return result
