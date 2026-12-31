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
    from botocore.config import Config as BotocoreConfig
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
    
    # Model mappings and provider model lists live in this file. Each key under
    # "model_mappings" is a Bedrock model ID; its value maps provider names to the
    # equivalent model on that provider.
    DEFAULT_CONFIG_PATH = Path(__file__).parent / "config" / "provider_config.json"

    # Used when the config has no "default_parameters" entry for a setting
    FALLBACK_DEFAULT_PARAMETERS: Dict[str, Any] = {"max_tokens": 4096, "temperature": 0.0}

    # Used for any setting the config's "fallback_strategy" leaves out
    FALLBACK_STRATEGY_DEFAULTS: Dict[str, Any] = {
        "enabled": True,
        "retry_attempts": 2,
        "timeout_seconds": None,
        "initial_backoff_seconds": 0.0,
        "backoff_multiplier": 2.0,
        "retryable_errors": [
            "badrequest", "rate limit", "credit", "quota", "timeout",
            "service unavailable", "429", "500", "502", "503",
        ],
    }

    # Used when the config's "providers" entry gives no env_var / requires_api_key
    PROVIDER_DEFAULTS: Dict[str, Dict[str, Any]] = {
        "bedrock": {"requires_api_key": False, "env_var": None},
        "anthropic": {"requires_api_key": True, "env_var": "ANTHROPIC_API_KEY"},
        "openai": {"requires_api_key": True, "env_var": "OPENAI_API_KEY"},
        "cohere": {"requires_api_key": True, "env_var": "COHERE_API_KEY"},
    }

    def __init__(self,
                 config: Optional[Union[Dict, str, Path]] = None,
                 model_id: Optional[str] = None,
                 max_tokens: Optional[int] = None,
                 temperature: Optional[float] = None,
                 top_k: int = 250,
                 top_p: float = 1.0):
        """
        Initialize LLM Provider Manager.

        Args:
            config: Configuration dict, file path, or None to load DEFAULT_CONFIG_PATH
            model_id: Primary model ID to use: a Bedrock ID or Claude API ID from the config's
                model_mappings. None uses the config's "default_model"
            max_tokens: Maximum tokens for responses. None uses the config's
                default_parameters.max_tokens
            temperature: Temperature for OpenAI and Cohere (never sent to Claude via Bedrock
                or Anthropic). None uses the config's default_parameters.temperature
            top_k: Top-k sampling parameter (not sent to any provider)
            top_p: Top-p (nucleus) sampling parameter (not sent to any provider)
        """
        self.top_k = top_k
        self.top_p = top_p

        self.logger = logging.getLogger(__name__)

        # Load configuration
        self.config = self._load_configuration(config)

        default_parameters = {**self.FALLBACK_DEFAULT_PARAMETERS, **self.config.get("default_parameters", {})}
        self.max_tokens = max_tokens if max_tokens is not None else default_parameters["max_tokens"]
        self.temperature = temperature if temperature is not None else default_parameters["temperature"]
        self.fallback_strategy: Dict[str, Any] = {
            **self.FALLBACK_STRATEGY_DEFAULTS, **self.config.get("fallback_strategy", {})
        }

        self.model_id = model_id or self._default_model_id(self.config)
        self.model_mappings: Dict[str, Dict[str, str]] = self.config.get("model_mappings", {})
        self._model_index = self._build_model_index(self.model_mappings)

        # Initialize provider registry
        self.providers: Dict[str, ProviderConfig] = {}
        self._register_default_providers()
        
        # Current active provider and LLM instance
        self.current_provider: Optional[str] = None
        self.current_llm: Optional[Any] = None
        
        
    def _load_configuration(self, config: Optional[Union[Dict, str, Path]]) -> Dict[str, Any]:
        """
        Load configuration from a dict or a JSON file.

        A config path that is missing or unreadable falls back to DEFAULT_CONFIG_PATH.
        The default file ships with the package, so failing to load it raises.
        """
        if isinstance(config, dict):
            return config

        if config is not None:
            config_path = Path(config)
            try:
                return self._read_config_file(config_path)
            except FileNotFoundError:
                self.logger.warning(
                    f"Configuration file {config_path} not found, using {self.DEFAULT_CONFIG_PATH}"
                )
            except (OSError, json.JSONDecodeError) as e:
                self.logger.error(
                    f"Failed to load configuration from {config_path}: {e}; using {self.DEFAULT_CONFIG_PATH}"
                )

        return self._read_config_file(self.DEFAULT_CONFIG_PATH)

    @staticmethod
    def _read_config_file(path: Path) -> Dict[str, Any]:
        with open(path, 'r', encoding='utf-8') as f:
            return json.load(f)

    @classmethod
    def _default_model_id(cls, config: Dict[str, Any]) -> str:
        """The config's "default_model", or the packaged config's when it has none."""
        return config.get("default_model") or cls._read_config_file(cls.DEFAULT_CONFIG_PATH)["default_model"]

    @staticmethod
    def _build_model_index(model_mappings: Dict[str, Dict[str, str]]) -> Dict[str, Dict[str, str]]:
        """
        Index each mapping entry by its Bedrock ID (the key) and by its Claude API ID,
        so model_id can be given in either format. Each indexed entry also carries
        its Bedrock ID under "bedrock".
        """
        index: Dict[str, Dict[str, str]] = {}
        for bedrock_id, mapping in model_mappings.items():
            entry = {"bedrock": bedrock_id, **mapping}
            index[bedrock_id] = entry
            anthropic_id = mapping.get("anthropic")
            if anthropic_id:
                index.setdefault(anthropic_id, entry)
        return index

    def _configured_models(self, provider_name: str) -> List[str]:
        """Model list for a provider from the config's "providers" section."""
        return self.config.get("providers", {}).get(provider_name, {}).get("models", [])

    def _register_default_providers(self):
        """
        Register default providers. Each provider's requires_api_key and env_var
        come from the config's "providers" section, else from PROVIDER_DEFAULTS.
        """
        imports = {
            "bedrock": (BEDROCK_AVAILABLE, _bedrock_import_error),
            "anthropic": (ANTHROPIC_AVAILABLE, _anthropic_import_error),
            "openai": (OPENAI_AVAILABLE, _openai_import_error),
            "cohere": (COHERE_AVAILABLE, _cohere_import_error),
        }
        config_providers = self.config.get("providers", {})
        self.providers = {}
        for name, (import_available, import_error) in imports.items():
            settings = {**self.PROVIDER_DEFAULTS[name], **config_providers.get(name, {})}
            self.providers[name] = ProviderConfig(
                name=name,
                models=self._configured_models(name),
                requires_api_key=settings["requires_api_key"],
                env_var=settings.get("env_var"),
                import_available=import_available,
                import_error=str(import_error) if import_error else None
            )

    def _get_api_key(self, provider_name: str) -> str:
        """The API key for a provider, read from its configured env_var."""
        env_var = self.providers[provider_name].env_var
        api_key = os.getenv(env_var) if env_var else None
        if not api_key:
            raise ValueError(f"{env_var} environment variable is required")
        return api_key

    def _timeout_kwargs(self, provider_name: str) -> Dict[str, Any]:
        """Constructor arguments that set the fallback_strategy's timeout_seconds, if any."""
        timeout = self.fallback_strategy.get("timeout_seconds")
        if timeout is None:
            return {}
        if provider_name == "bedrock":
            return {"config": BotocoreConfig(connect_timeout=timeout, read_timeout=timeout)}
        if provider_name == "cohere":
            return {"timeout_seconds": timeout}
        return {"timeout": timeout}

    def claude_thinking_settings(self) -> Dict[str, Any]:
        """
        This model's entry in default_parameters.claude_thinking ({"thinking": {...}}
        and/or {"effort": "..."}), looked up by its Claude API ID; {} if it has none.
        """
        table = self.config.get("default_parameters", {}).get("claude_thinking", {})
        key = self._model_index.get(self.model_id, {}).get("anthropic", self.model_id)
        settings = table.get(key)
        return dict(settings) if isinstance(settings, dict) else {}

    def _claude_body_fields(self) -> Dict[str, Any]:
        """claude_thinking_settings() as Messages API request fields."""
        settings = self.claude_thinking_settings()
        fields: Dict[str, Any] = {}
        if settings.get("thinking"):
            fields["thinking"] = dict(settings["thinking"])
        if settings.get("effort"):
            fields["output_config"] = {"effort": settings["effort"]}
        return fields

    def max_attempts(self) -> int:
        """Total extraction attempts: 1, plus retry_attempts if fallback is enabled."""
        if not self.fallback_strategy.get("enabled", True):
            return 1
        return 1 + max(0, int(self.fallback_strategy.get("retry_attempts", 0)))

    def is_retryable_error(self, error: Union[Exception, str]) -> bool:
        """True if the error message contains one of the configured retryable_errors."""
        message = str(error).lower()
        return any(keyword.lower() in message for keyword in self.fallback_strategy.get("retryable_errors", []))

    def backoff_seconds(self, retry_number: int) -> float:
        """Seconds to wait before retry number retry_number (1 for the first retry)."""
        initial = float(self.fallback_strategy.get("initial_backoff_seconds") or 0.0)
        multiplier = float(self.fallback_strategy.get("backoff_multiplier", 1.0))
        return initial * multiplier ** max(0, retry_number - 1)
    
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
        # Order by each provider's "priority" in the config (lowest first); providers
        # without one keep their registration order after those that have one.
        config_providers = self.config.get("providers", {})
        ordered = sorted(
            self.providers,
            key=lambda name: config_providers.get(name, {}).get("priority", float("inf"))
        )
        return [name for name in ordered if self.is_provider_available(name)]
    
    def get_mapped_model_id(self, provider_name: str) -> str:
        """
        Get the model ID to send to a provider, looked up in the config's model_mappings.

        Returns self.model_id unchanged when it has no mapping or the mapping has no
        entry for that provider.
        """
        mapping = self._model_index.get(self.model_id)
        if mapping is None:
            return self.model_id
        return mapping.get(provider_name, self.model_id)

    def _setup_bedrock_llm(self) -> Any:
        """Setup AWS Bedrock LLM."""
        if not BEDROCK_AVAILABLE:
            raise ImportError(f"Bedrock not available: {_bedrock_import_error}")

        model_id = self.get_mapped_model_id("bedrock")
        # No temperature/top_p/top_k: Claude Haiku 5.5, Sonnet 5.6, Opus 5.6 and
        # Fable 5.2 reject top_k and any non-default temperature/top_p with a 400.
        # Thinking and effort come from default_parameters.claude_thinking; ChatBedrock
        # merges model_kwargs into the InvokeModel request body.
        body_fields = self._claude_body_fields()
        llm = ChatBedrock(
            model=model_id,
            provider=self._bedrock_provider(model_id),
            max_tokens=self.max_tokens,
            **({"model_kwargs": body_fields} if body_fields else {}),
            **self._timeout_kwargs("bedrock"),
        )
        self.logger.info(f"Initialized AWS Bedrock with model: {model_id}")
        return llm

    @staticmethod
    def _bedrock_provider(model_id: str) -> Optional[str]:
        """
        Provider for ChatBedrock. langchain_aws infers it from the model ID but doesn't
        recognize the "global." inference-profile prefix, so name Anthropic explicitly.
        Returns None for other models to keep langchain_aws's own inference.
        """
        parts = model_id.split(".", maxsplit=2)
        return "anthropic" if "anthropic" in parts[:2] else None
    
    def _setup_anthropic_llm(self) -> Any:
        """Setup Anthropic Claude LLM."""
        if not ANTHROPIC_AVAILABLE:
            raise ImportError(f"Anthropic not available: {_anthropic_import_error}")
        
        api_key = self._get_api_key("anthropic")
        
        model_id = self.get_mapped_model_id("anthropic")
        # No temperature/top_p/top_k, for the same reason as _setup_bedrock_llm.
        # thinking uses ChatAnthropic's own field; output_config goes through
        # extra_body because the installed anthropic SDK has no parameter for it.
        body_fields = self._claude_body_fields()
        thinking_kwargs: Dict[str, Any] = {}
        if "thinking" in body_fields:
            thinking_kwargs["thinking"] = body_fields.pop("thinking")
        if body_fields:
            thinking_kwargs["model_kwargs"] = {"extra_body": body_fields}
        llm = ChatAnthropic(
            model=model_id,
            api_key=api_key,
            max_tokens=self.max_tokens,
            **thinking_kwargs,
            **self._timeout_kwargs("anthropic"),
        )
        self.logger.info(f"Initialized Anthropic Claude with model: {model_id}")
        return llm
    
    def _setup_openai_llm(self) -> Any:
        """Setup OpenAI LLM."""
        if not OPENAI_AVAILABLE:
            raise ImportError(f"OpenAI not available: {_openai_import_error}")
        
        api_key = self._get_api_key("openai")
        
        model_id = self.get_mapped_model_id("openai")
        llm = ChatOpenAI(
            model=model_id,
            api_key=api_key,
            max_tokens=self.max_tokens,
            temperature=self.temperature,
            **self._timeout_kwargs("openai"),
        )
        self.logger.info(f"Initialized OpenAI with model: {model_id}")
        return llm
    
    def _setup_cohere_llm(self) -> Any:
        """Setup Cohere LLM.""" 
        if not COHERE_AVAILABLE:
            raise ImportError(f"Cohere not available: {_cohere_import_error}")
        
        api_key = self._get_api_key("cohere")
        
        model_id = self.get_mapped_model_id("cohere")
        llm = ChatCohere(
            model=model_id,
            cohere_api_key=api_key,
            max_tokens=self.max_tokens,
            temperature=self.temperature,
            **self._timeout_kwargs("cohere"),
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