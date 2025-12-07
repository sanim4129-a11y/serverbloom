import os
import logging
from typing import Dict, Any, Optional

logger = logging.getLogger(__name__)

class LLMService:
    """Service for managing LLM connections and dependencies"""
    
    def __init__(self):
        self.available_providers = self._detect_providers()
    
    def _detect_providers(self) -> Dict[str, bool]:
        """Detect available LLM providers"""
        providers = {
            "openai": False,
            "anthropic": False,
            "ollama": False,
            "huggingface": False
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
            
        return providers
    
    def check_dependencies(self) -> Dict[str, Any]:
        """Check if all required dependencies are available"""
        dependencies = {
            "fastapi": False,
            "uvicorn": False,
            "crewai": False,
            "langchain_openai": False,
            "langchain_anthropic": False,
            "langchain_community": False,
            "openai": False,
            "python_dotenv": False,
            "ftplib": True  # Built-in
        }
        
        try:
            import fastapi
            dependencies["fastapi"] = True
        except ImportError:
            pass
            
        try:
            import uvicorn
            dependencies["uvicorn"] = True
        except ImportError:
            pass
            
        try:
            import crewai
            dependencies["crewai"] = True
        except ImportError:
            pass
            
        try:
            import langchain_openai
            dependencies["langchain_openai"] = True
        except ImportError:
            pass
            
        try:
            import langchain_anthropic
            dependencies["langchain_anthropic"] = True
        except ImportError:
            pass
            
        try:
            import langchain_community
            dependencies["langchain_community"] = True
        except ImportError:
            pass
            
        try:
            import openai
            dependencies["openai"] = True
        except ImportError:
            pass
            
        try:
            import dotenv
            dependencies["python_dotenv"] = True
        except ImportError:
            pass
        
        all_available = all(dependencies.values())
        
        return {
            "dependencies": dependencies,
            "all_available": all_available,
            "llm_providers": self.available_providers
        }
    
    def get_llm(self, provider: str, model: str, **kwargs):
        """Get LLM instance for specified provider"""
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
            
        else:
            # Fallback to OpenAI or first available provider
            if self.available_providers["openai"]:
                from langchain_openai import ChatOpenAI
                return ChatOpenAI(
                    model="gpt-4",
                    temperature=kwargs.get("temperature", 0.1),
                    max_tokens=kwargs.get("max_tokens", 4000)
                )
            else:
                raise ValueError("No LLM providers available. Please install required dependencies.")