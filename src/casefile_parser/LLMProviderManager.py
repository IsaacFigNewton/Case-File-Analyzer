#!/usr/bin/env python3
"""
LLMProviderManager for centralized LLM provider initialization, configuration, and fallback logic.

This module extracts all LLM provider management logic from LangchainParser to follow 
Single Responsibility Principle and reduce code duplication.
"""

import os
import json
import logging
from typing import Dict, List, Optional, Any, Type, Protocol, Union
from dataclasses import dataclass
from pathlib import Path

# Provider imports with error handling
try:
    import boto3
    from botocore.exceptions import ClientError
    from langchain_aws.chat_models import ChatBedrock
    BEDROCK_AVAILABLE = True
    _bedrock_import_error = None
except ImportError as e:
    BEDROCK_AVAILABLE = False
    _bedrock_import_error = e

try:
    from langchain_anthropic import ChatAnthropic
    ANTHROPIC_AVAILABLE = True
    _anthropic_import_error = None
except ImportError as e:
    ANTHROPIC_AVAILABLE = False
    _anthropic_import_error = e

try:
    from langchain_openai import ChatOpenAI
    OPENAI_AVAILABLE = True
    _openai_import_error = None
except ImportError as e:
    OPENAI_AVAILABLE = False
    _openai_import_error = e

try:
    from langchain_cohere import ChatCohere
    COHERE_AVAILABLE = True
    _cohere_import_error = None
except ImportError as e:
    COHERE_AVAILABLE = False
    _cohere_import_error = e


class ILLMProvider(Protocol):
    """Protocol defining the interface for LLM providers."""
    
    def initialize(self, config: Dict[str, Any]) -> Any:
        """Initialize the provider with configuration."""
        ...
    
    def is_available(self) -> bool:
        """Check if provider is available (imports successful and credentials present)."""
        ...
    
    def get_model_mappings(self) -> Dict[str, str]:
        """Get model ID mappings for this provider."""
        ...


@dataclass
class ProviderConfig:
    """Configuration for an LLM provider."""
    name: str
    models: List[str]
    requires_api_key: bool
    env_var: Optional[str] = None
    import_available: bool = True
    import_error: Optional[str] = None


class LLMProviderManager:
    """
    Centralized manager for LLM providers with fallback support.
    
    This class consolidates all provider initialization, configuration, and fallback logic
    from the original LangchainParser, reducing complexity and improving maintainability.
    """
    
    # Default model mappings (synchronized with provider_config.json)
    # Maps both Bedrock format (anthropic.model-v1:0) and direct Anthropic format (model-id)
    DEFAULT_MODEL_MAPPINGS = {
        # Bedrock format mappings
        "anthropic.claude-3-5-haiku-20241022-v1:0": {
            "bedrock": "anthropic.claude-3-5-haiku-20241022-v1:0",
            "anthropic": "claude-3-5-haiku-20241022",
            "cohere": "command"
        },
        "anthropic.claude-sonnet-4-20250514-v1:0": {
            "bedrock": "anthropic.claude-sonnet-4-20250514-v1:0",
            "anthropic": "claude-sonnet-4-20250514",
            "cohere": "command-r"
        },
        "anthropic.claude-opus-4-20250514-v1:0": {
            "bedrock": "anthropic.claude-opus-4-20250514-v1:0",
            "anthropic": "claude-opus-4-20250514",
            "cohere": "command-r-plus"
        },
        "anthropic.claude-3-5-sonnet-20240620-v1:0": {
            "bedrock": "anthropic.claude-3-5-sonnet-20240620-v1:0",
            "anthropic": "claude-3-5-sonnet-20240620",
            "cohere": "command-r-plus"
        },
        # Direct Anthropic format mappings
        "claude-3-5-haiku-20241022": {
            "bedrock": "anthropic.claude-3-5-haiku-20241022-v1:0",
            "anthropic": "claude-3-5-haiku-20241022",
            "cohere": "command"
        },
        "claude-sonnet-4-20250514": {
            "bedrock": "anthropic.claude-sonnet-4-20250514-v1:0",
            "anthropic": "claude-sonnet-4-20250514",
            "cohere": "command-r"
        },
        "claude-opus-4-20250514": {
            "bedrock": "anthropic.claude-opus-4-20250514-v1:0",
            "anthropic": "claude-opus-4-20250514",
            "cohere": "command-r-plus"
        },
        "claude-3-5-sonnet-20240620": {
            "bedrock": "anthropic.claude-3-5-sonnet-20240620-v1:0",
            "anthropic": "claude-3-5-sonnet-20240620",
            "cohere": "command-r-plus"
        }
    }
    
    def __init__(self,
                 config: Optional[Union[Dict, str, Path]] = None,
                 model_id: str = "claude-sonnet-4-20250514",
                 max_tokens: int = 4096,
                 temperature: float = 0.0,
                 top_k: int = 250,
                 top_p: float = 1.0):
        """
        Initialize LLM Provider Manager.
        
        Args:
            config: Configuration dict, file path, or None for defaults
            model_id: Primary model ID to use
            max_tokens: Maximum tokens for responses
            temperature: Temperature for response generation
            top_k: Top-k sampling parameter
            top_p: Top-p (nucleus) sampling parameter
        """
        self.model_id = model_id
        self.max_tokens = max_tokens
        self.temperature = temperature
        self.top_k = top_k
        self.top_p = top_p
        
        self.logger = logging.getLogger(__name__)
        
        # Load configuration
        self.config = self._load_configuration(config)
        self.model_mappings = self.config.get("model_mappings", self.DEFAULT_MODEL_MAPPINGS)
        
        # Initialize provider registry
        self.providers: Dict[str, ProviderConfig] = {}
        self._register_default_providers()
        
        # Current active provider and LLM instance
        self.current_provider: Optional[str] = None
        self.current_llm: Optional[Any] = None
        
        
    def _load_configuration(self, config: Optional[Union[Dict, str, Path]]) -> Dict[str, Any]:
        """Load configuration from various sources."""
        if config is None:
            return {"model_mappings": self.DEFAULT_MODEL_MAPPINGS}
        
        if isinstance(config, dict):
            return config
        
        # Load from file
        config_path = Path(config)
        if not config_path.exists():
            self.logger.warning(f"Configuration file {config_path} not found, using defaults")
            return {"model_mappings": self.DEFAULT_MODEL_MAPPINGS}
        
        try:
            with open(config_path, 'r', encoding='utf-8') as f:
                return json.load(f)
        except Exception as e:
            self.logger.error(f"Failed to load configuration from {config_path}: {e}")
            return {"model_mappings": self.DEFAULT_MODEL_MAPPINGS}
    
    def _register_default_providers(self):
        """Register default providers with their configurations."""
        self.providers = {
            "bedrock": ProviderConfig(
                name="bedrock",
                models=["anthropic.claude-3-haiku-20240307-v1:0", "anthropic.claude-sonnet-4-20250514-v1:0",
                        "anthropic.claude-opus-4-20250514-v1:0", "anthropic.claude-3-5-sonnet-20240620-v1:0"],
                requires_api_key=False,
                import_available=BEDROCK_AVAILABLE,
                import_error=str(_bedrock_import_error) if _bedrock_import_error else None
            ),
            "anthropic": ProviderConfig(
                name="anthropic",
                models=["claude-3-5-haiku-20241022", "claude-sonnet-4-20250514",
                        "claude-opus-4-20250514", "claude-3-5-sonnet-20240620"],
                requires_api_key=True,
                env_var="ANTHROPIC_API_KEY",
                import_available=ANTHROPIC_AVAILABLE,
                import_error=str(_anthropic_import_error) if _anthropic_import_error else None
            ),
            "cohere": ProviderConfig(
                name="cohere",
                models=["command", "command-r", "command-r-plus"],
                requires_api_key=True,
                env_var="COHERE_API_KEY",
                import_available=COHERE_AVAILABLE,
                import_error=str(_cohere_import_error) if _cohere_import_error else None
            )
        }
    
    def register_provider(self, name: str, provider_config: ProviderConfig):
        """Register a new provider dynamically."""
        self.providers[name] = provider_config
        self.logger.info(f"Registered provider: {name}")
    
    def is_provider_available(self, provider_name: str) -> bool:
        """
        Check if a provider is available (imports successful and properly configured).
        
        Args:
            provider_name: Name of the provider to check
            
        Returns:
            bool: True if provider is available and configured
        """
        if provider_name not in self.providers:
            return False
        
        provider = self.providers[provider_name]
        
        # Check import availability
        if not provider.import_available:
            return False
        
        # Special handling for Bedrock - requires AWS configuration
        if provider_name == "bedrock":
            return self._check_bedrock_availability()
        
        # Check API key if required
        if provider.requires_api_key and provider.env_var:
            api_key = os.getenv(provider.env_var)
            if not api_key:
                return False
        
        return True
    
    def _check_bedrock_availability(self) -> bool:
        """
        Check if AWS Bedrock is properly configured and accessible.
        
        Returns:
            bool: True if Bedrock can be initialized
        """
        if not BEDROCK_AVAILABLE:
            return False
        
        try:
            # Test AWS session creation with minimal overhead
            session = boto3.Session()
            
            # Check if we can get credentials
            try:
                credentials = session.get_credentials()
                if not credentials:
                    self.logger.debug("Bedrock unavailable: No AWS credentials found")
                    return False
            except Exception as e:
                self.logger.debug(f"Bedrock unavailable: Failed to get credentials: {e}")
                return False
            
            # Check if region is configured
            region = session.region_name
            if not region:
                # Try to get region from various sources
                region = os.getenv('AWS_DEFAULT_REGION') or os.getenv('AWS_REGION')
                if not region:
                    self.logger.debug("Bedrock unavailable: No AWS region configured")
                    return False
            
            self.logger.debug(f"Bedrock available with region: {region}")
            return True
            
        except Exception as e:
            self.logger.debug(f"Bedrock unavailable: {e}")
            return False
    
    
    def get_available_providers(self) -> List[str]:
        """Get list of available provider names in priority order."""
        available = []

        # Priority order: bedrock (no API key needed), anthropic, cohere
        # Note: OpenAI removed from fallback chain per user request
        priority_order = ["bedrock", "anthropic", "cohere"]

        for provider_name in priority_order:
            if provider_name in self.providers and self.is_provider_available(provider_name):
                available.append(provider_name)

        # Add any other registered providers not in priority list
        for provider_name in self.providers:
            if provider_name not in priority_order and self.is_provider_available(provider_name):
                available.append(provider_name)
        
        return available
    
    def get_mapped_model_id(self, provider_name: str) -> str:
        """Get the mapped model ID for a specific provider."""
        if self.model_id in self.model_mappings:
            mapping = self.model_mappings[self.model_id]
            return mapping.get(provider_name, self.model_id)
        return self.model_id
    
    def _setup_bedrock_llm(self) -> Any:
        """Setup AWS Bedrock LLM."""
        if not BEDROCK_AVAILABLE:
            raise ImportError(f"Bedrock not available: {_bedrock_import_error}")
        
        llm = ChatBedrock(
            model=self.model_id,
            model_kwargs={
                "max_tokens": self.max_tokens,
                "temperature": self.temperature,
                "top_k": self.top_k,
                "top_p": self.top_p,
            },
        )
        self.logger.info(f"Initialized AWS Bedrock with model: {self.model_id}")
        return llm
    
    def _setup_anthropic_llm(self) -> Any:
        """Setup Anthropic Claude LLM."""
        if not ANTHROPIC_AVAILABLE:
            raise ImportError(f"Anthropic not available: {_anthropic_import_error}")
        
        api_key = os.getenv("ANTHROPIC_API_KEY")
        if not api_key:
            raise ValueError("ANTHROPIC_API_KEY environment variable is required")
        
        model_id = self.get_mapped_model_id("anthropic")
        llm = ChatAnthropic(
            model=model_id,
            api_key=api_key,
            max_tokens=self.max_tokens,
            temperature=self.temperature
        )
        self.logger.info(f"Initialized Anthropic Claude with model: {model_id}")
        return llm
    
    def _setup_openai_llm(self) -> Any:
        """Setup OpenAI LLM."""
        if not OPENAI_AVAILABLE:
            raise ImportError(f"OpenAI not available: {_openai_import_error}")
        
        api_key = os.getenv("OPENAI_API_KEY")
        if not api_key:
            raise ValueError("OPENAI_API_KEY environment variable is required")
        
        model_id = self.get_mapped_model_id("openai")
        llm = ChatOpenAI(
            model=model_id,
            api_key=api_key,
            max_tokens=self.max_tokens,
            temperature=self.temperature
        )
        self.logger.info(f"Initialized OpenAI with model: {model_id}")
        return llm
    
    def _setup_cohere_llm(self) -> Any:
        """Setup Cohere LLM.""" 
        if not COHERE_AVAILABLE:
            raise ImportError(f"Cohere not available: {_cohere_import_error}")
        
        api_key = os.getenv("COHERE_API_KEY")
        if not api_key:
            raise ValueError("COHERE_API_KEY environment variable is required")
        
        model_id = self.get_mapped_model_id("cohere")
        llm = ChatCohere(
            model=model_id,
            cohere_api_key=api_key,
            max_tokens=self.max_tokens,
            temperature=self.temperature
        )
        self.logger.info(f"Initialized Cohere with model: {model_id}")
        return llm
    
    def get_provider(self, preferred: Optional[str] = None) -> Any:
        """
        Get best available provider with fallback.
        
        Args:
            preferred: Preferred provider name, or None for automatic selection
            
        Returns:
            LLM instance from the selected provider
            
        Raises:
            RuntimeError: If no providers are available
        """
        available_providers = self.get_available_providers()
        
        if not available_providers:
            self._raise_no_providers_error()
        
        # Use preferred provider if available
        if preferred and preferred in available_providers:
            target_provider = preferred
        else:
            target_provider = available_providers[0]
        
        # Setup LLM for selected provider
        try:
            if target_provider == "bedrock":
                llm = self._setup_bedrock_llm()
            elif target_provider == "anthropic":
                llm = self._setup_anthropic_llm()
            elif target_provider == "openai":
                llm = self._setup_openai_llm()
            elif target_provider == "cohere":
                llm = self._setup_cohere_llm()
            else:
                raise ValueError(f"Unknown provider: {target_provider}")
            
            self.current_provider = target_provider
            self.current_llm = llm
            return llm
            
        except Exception as e:
            self.logger.error(f"Failed to initialize {target_provider}: {e}")
            # Try next available provider
            remaining_providers = [p for p in available_providers if p != target_provider]
            if remaining_providers:
                self.logger.info(f"Falling back to next provider: {remaining_providers[0]}")
                return self.get_provider(preferred=remaining_providers[0])
            else:
                raise RuntimeError(f"All providers failed. Last error: {e}")
    
    def fallback_to_next_provider(self) -> Optional[Any]:
        """
        Fallback to the next available provider.
        
        Returns:
            New LLM instance, or None if no more providers available
        """
        if not self.current_provider:
            return self.get_provider()
        
        available_providers = self.get_available_providers()
        
        # Find current provider index
        try:
            current_index = available_providers.index(self.current_provider)
            if current_index + 1 < len(available_providers):
                next_provider = available_providers[current_index + 1]
                self.logger.info(f"Falling back from {self.current_provider} to {next_provider}")
                return self.get_provider(preferred=next_provider)
        except ValueError:
            pass
        
        self.logger.warning("No more providers available for fallback")
        return None
    
    def get_provider_status(self) -> Dict[str, Dict[str, Any]]:
        """
        Get comprehensive status of all providers.
        
        Returns:
            Dict mapping provider names to their status information
        """
        status = {}
        
        for provider_name, provider_config in self.providers.items():
            provider_status = {
                "available": self.is_provider_available(provider_name),
                "import_available": provider_config.import_available,
                "requires_api_key": provider_config.requires_api_key,
                "models": provider_config.models,
                "current": provider_name == self.current_provider
            }
            
            if not provider_config.import_available:
                provider_status["import_error"] = provider_config.import_error
            
            if provider_config.requires_api_key:
                api_key_present = bool(os.getenv(provider_config.env_var)) if provider_config.env_var else False
                provider_status["api_key_present"] = api_key_present
                provider_status["env_var"] = provider_config.env_var
            
            status[provider_name] = provider_status
        
        return status
    
    def _raise_no_providers_error(self):
        """Raise a comprehensive error when no providers are available."""
        error_parts = ["No LLM providers are available."]
        
        # Check specific provider availability and provide targeted error messages
        missing_providers = []
        installation_commands = []
        
        for provider_name, provider_config in self.providers.items():
            if not provider_config.import_available:
                missing_providers.append(provider_name.title())
                if provider_name == "bedrock":
                    installation_commands.append("pip install langchain-aws boto3")
                elif provider_name == "anthropic":
                    installation_commands.append("pip install langchain-anthropic")
                elif provider_name == "openai":
                    installation_commands.append("pip install langchain-openai")
                elif provider_name == "cohere":
                    installation_commands.append("pip install langchain-cohere")
            elif provider_config.requires_api_key and not os.getenv(provider_config.env_var):
                error_parts.append(f"{provider_name.title()}: API key missing ({provider_config.env_var})")
        
        if missing_providers:
            error_parts.append(f"Missing providers: {', '.join(missing_providers)}")
        
        if installation_commands:
            unique_commands = list(set(installation_commands))
            if len(unique_commands) == 1:
                error_parts.append(f"Install with: {unique_commands[0]}")
            else:
                error_parts.append("Install one or more providers with:")
                for cmd in unique_commands:
                    error_parts.append(f"  {cmd}")
        
        error_parts.append("Or install all providers with: pip install langchain-aws langchain-anthropic langchain-openai langchain-cohere boto3")
        
        raise RuntimeError("\n".join(error_parts))


# Convenience functions for backward compatibility
def create_default_provider_manager(**kwargs) -> LLMProviderManager:
    """Create a provider manager with default settings."""
    return LLMProviderManager(**kwargs)


def get_available_providers() -> List[str]:
    """Get list of available provider names (convenience function)."""
    manager = create_default_provider_manager()
    return manager.get_available_providers()