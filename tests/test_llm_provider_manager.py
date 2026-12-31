#!/usr/bin/env python3
"""
Comprehensive unit tests for LLMProviderManager.

These tests cover the requirements specified in the TODO.md:
- test_provider_registration: Verify dynamic provider registration
- test_provider_fallback: Test automatic fallback on failure  
- test_configuration_loading: Test configuration from file/dict
- test_get_available_providers: Verify provider availability checking
"""

import pytest
import os
import json
import sys
import tempfile
from unittest.mock import Mock, patch, MagicMock
from pathlib import Path

# Add src to path for imports
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))

from casefile_parser.LLMProviderManager import (
    LLMProviderManager,
    ProviderConfig,
    create_default_provider_manager,
    get_available_providers
)


class TestLLMProviderManager:
    """Test suite for LLMProviderManager class."""
    
    def setup_method(self):
        """Set up test fixtures before each test method."""
        # Mock environment variables to avoid dependency on real API keys
        self.env_patcher = patch.dict(os.environ, {
            'ANTHROPIC_API_KEY': 'test-anthropic-key',
            'OPENAI_API_KEY': 'test-openai-key', 
            'COHERE_API_KEY': 'test-cohere-key'
        })
        self.env_patcher.start()
        
        # Mock all provider imports as available for consistent testing
        self.import_patches = [
            patch('casefile_parser.LLMProviderManager.BEDROCK_AVAILABLE', True),
            patch('casefile_parser.LLMProviderManager.ANTHROPIC_AVAILABLE', True), 
            patch('casefile_parser.LLMProviderManager.OPENAI_AVAILABLE', True),
            patch('casefile_parser.LLMProviderManager.COHERE_AVAILABLE', True)
        ]
        
        for patcher in self.import_patches:
            patcher.start()
    
    def teardown_method(self):
        """Clean up after each test method.""" 
        self.env_patcher.stop()
        for patcher in self.import_patches:
            patcher.stop()
    
    def test_initialization_with_defaults(self):
        """Test LLMProviderManager initialization with default parameters."""
        manager = LLMProviderManager()
        
        assert manager.model_id == LLMProviderManager._read_config_file(
            LLMProviderManager.DEFAULT_CONFIG_PATH
        )["default_model"]
        assert manager.max_tokens == 4096
        assert manager.temperature == 0.0
        assert manager.top_k == 250
        assert manager.top_p == 1.0
        
        # Check that default providers are registered
        assert "bedrock" in manager.providers
        assert "anthropic" in manager.providers
        assert "openai" in manager.providers  
        assert "cohere" in manager.providers
    
    def test_initialization_with_custom_parameters(self):
        """Test LLMProviderManager initialization with custom parameters."""
        manager = LLMProviderManager(
            model_id="custom-model",
            max_tokens=2048,
            temperature=0.5,
            top_k=100,
            top_p=0.8
        )
        
        assert manager.model_id == "custom-model"
        assert manager.max_tokens == 2048
        assert manager.temperature == 0.5
        assert manager.top_k == 100
        assert manager.top_p == 0.8
    
    def test_configuration_loading_from_dict(self):
        """Test configuration loading: Test configuration from file/dict."""
        config = {
            "model_mappings": {
                "test-model": {
                    "anthropic": "test-anthropic-model",
                    "openai": "test-openai-model"
                }
            }
        }
        
        manager = LLMProviderManager(config=config)
        assert manager.model_mappings == config["model_mappings"]

    def test_default_model_from_config(self):
        """model_id defaults to the config's default_model."""
        manager = LLMProviderManager(config={"default_model": "test-model", "model_mappings": {}})
        assert manager.model_id == "test-model"

    def test_default_model_falls_back_to_packaged_config(self):
        """A config without default_model uses the packaged config's default_model."""
        manager = LLMProviderManager(config={"model_mappings": {}})
        with open(LLMProviderManager.DEFAULT_CONFIG_PATH, encoding="utf-8") as f:
            assert manager.model_id == json.load(f)["default_model"]
    
    def test_configuration_loading_from_file(self):
        """Test configuration loading from JSON file."""
        config_data = {
            "model_mappings": {
                "file-test-model": {
                    "anthropic": "file-anthropic-model"
                }
            }
        }
        
        with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False) as f:
            json.dump(config_data, f)
            config_file = f.name
        
        try:
            manager = LLMProviderManager(config=config_file)
            assert manager.model_mappings == config_data["model_mappings"]
        finally:
            os.unlink(config_file)
    
    def test_configuration_loading_file_not_found(self):
        """Test graceful handling of missing configuration file."""
        manager = LLMProviderManager(config="nonexistent_config.json")

        # Should fall back to the packaged provider_config.json
        with open(LLMProviderManager.DEFAULT_CONFIG_PATH, encoding="utf-8") as f:
            default_config = json.load(f)
        assert manager.model_mappings == default_config["model_mappings"]

    def test_configuration_loading_default_file(self):
        """With no config argument, mappings and provider models come from provider_config.json."""
        manager = LLMProviderManager()

        with open(LLMProviderManager.DEFAULT_CONFIG_PATH, encoding="utf-8") as f:
            default_config = json.load(f)
        assert manager.model_mappings == default_config["model_mappings"]
        assert manager.providers["bedrock"].models == default_config["providers"]["bedrock"]["models"]
        assert manager.providers["anthropic"].models == default_config["providers"]["anthropic"]["models"]
        assert manager.providers["cohere"].models == default_config["providers"]["cohere"]["models"]
    
    def test_provider_registration(self):
        """Test provider registration: Verify dynamic provider registration."""
        manager = LLMProviderManager()
        
        # Create custom provider config
        custom_provider = ProviderConfig(
            name="custom_provider",
            models=["custom-model-1", "custom-model-2"],
            requires_api_key=True,
            env_var="CUSTOM_API_KEY",
            import_available=True
        )
        
        # Register the custom provider
        manager.register_provider("custom_provider", custom_provider)
        
        # Verify registration
        assert "custom_provider" in manager.providers
        assert manager.providers["custom_provider"] == custom_provider
    
    def test_get_available_providers(self):
        """Test get_available_providers: Verify provider availability checking."""
        manager = LLMProviderManager()
        available = manager.get_available_providers()
        
        # With mocked environment variables, providers with API keys should be available
        # Bedrock will only be available if AWS is properly configured
        expected_providers = ["anthropic", "openai", "cohere"]
        for provider in expected_providers:
            assert provider in available
    
    def test_get_available_providers_with_missing_api_keys(self):
        """Test provider availability when API keys are missing."""
        with patch.dict(os.environ, {}, clear=True):
            manager = LLMProviderManager()
            available = manager.get_available_providers()
            
            # No providers should be available when API keys are missing
            # and AWS credentials are not configured
            assert len(available) == 0
            assert "anthropic" not in available
            assert "openai" not in available
            assert "cohere" not in available
    
    def test_is_provider_available(self):
        """Test individual provider availability checking."""
        manager = LLMProviderManager()
        
        # With mocked API keys, providers with API keys should be available
        # Bedrock requires proper AWS configuration
        assert manager.is_provider_available("bedrock") == False  # No AWS config
        assert manager.is_provider_available("anthropic") == True
        assert manager.is_provider_available("openai") == True
        assert manager.is_provider_available("cohere") == True
        
        # Non-existent provider should be unavailable
        assert manager.is_provider_available("nonexistent") == False
    
    def test_is_provider_available_import_unavailable(self):
        """Test provider availability when imports are unavailable."""
        manager = LLMProviderManager()
        
        # Modify a provider's import availability
        manager.providers["anthropic"].import_available = False
        
        assert manager.is_provider_available("anthropic") == False
    
    def test_get_mapped_model_id(self):
        """Test model ID mapping functionality."""
        manager = LLMProviderManager(model_id="global.anthropic.claude-haiku-5-5")

        # Test mapped model IDs
        assert manager.get_mapped_model_id("bedrock") == "global.anthropic.claude-haiku-5-5"
        assert manager.get_mapped_model_id("anthropic") == "claude-haiku-5-5"
        assert manager.get_mapped_model_id("openai") == "gpt-6-luna"
        assert manager.get_mapped_model_id("cohere") == "command-r7b-12-2024"

        # A Claude API ID resolves to the same mapping entry
        manager.model_id = "claude-haiku-5-5"
        assert manager.get_mapped_model_id("bedrock") == "global.anthropic.claude-haiku-5-5"
        assert manager.get_mapped_model_id("cohere") == "command-r7b-12-2024"

        # Test unmapped model ID (should return original)
        manager.model_id = "unmapped-model"
        assert manager.get_mapped_model_id("anthropic") == "unmapped-model"
    
    @patch('casefile_parser.LLMProviderManager.ChatBedrock')
    def test_setup_bedrock_llm(self, mock_bedrock):
        """Test Bedrock LLM setup."""
        mock_llm = Mock()
        mock_bedrock.return_value = mock_llm
        
        manager = LLMProviderManager()
        result = manager._setup_bedrock_llm()
        
        # Verify ChatBedrock was called with correct parameters
        # Sampling params are not sent; provider is explicit for global. profiles
        mock_bedrock.assert_called_once_with(
            model="global.anthropic.claude-sonnet-5-6",
            provider="anthropic",
            max_tokens=manager.max_tokens,
        )
        assert result == mock_llm

    @patch('casefile_parser.LLMProviderManager.ChatBedrock')
    def test_setup_bedrock_llm_maps_claude_api_id(self, mock_bedrock):
        """A Claude API model ID is sent to Bedrock as its mapped Bedrock ID."""
        manager = LLMProviderManager(model_id="claude-haiku-5-5")
        manager._setup_bedrock_llm()

        assert mock_bedrock.call_args.kwargs["model"] == "global.anthropic.claude-haiku-5-5"

    def test_bedrock_provider(self):
        """Anthropic is named for any Bedrock ID form; other models are left to langchain_aws."""
        assert LLMProviderManager._bedrock_provider("global.anthropic.claude-opus-5-6") == "anthropic"
        assert LLMProviderManager._bedrock_provider("us.anthropic.claude-opus-5-6") == "anthropic"
        assert LLMProviderManager._bedrock_provider("anthropic.claude-haiku-5-5") == "anthropic"
        assert LLMProviderManager._bedrock_provider("meta.llama3-70b-instruct-v1:0") is None
    
    @patch('casefile_parser.LLMProviderManager.ChatAnthropic')
    def test_setup_anthropic_llm(self, mock_anthropic):
        """Test Anthropic LLM setup."""
        mock_llm = Mock()
        mock_anthropic.return_value = mock_llm
        
        manager = LLMProviderManager()
        result = manager._setup_anthropic_llm()
        
        # Verify ChatAnthropic was called with correct parameters
        mock_anthropic.assert_called_once_with(
            model="claude-sonnet-5-6",  # Mapped model ID
            api_key="test-anthropic-key",
            max_tokens=manager.max_tokens,
        )
        assert result == mock_llm
    
    @patch('casefile_parser.LLMProviderManager.ChatOpenAI')
    def test_setup_openai_llm(self, mock_openai):
        """Test OpenAI LLM setup."""
        mock_llm = Mock()
        mock_openai.return_value = mock_llm
        
        manager = LLMProviderManager()
        result = manager._setup_openai_llm()
        
        # Verify ChatOpenAI was called with correct parameters
        mock_openai.assert_called_once_with(
            model="gpt-6.2-sol",  # Mapped model ID
            api_key="test-openai-key",
            max_tokens=manager.max_tokens,
            temperature=manager.temperature
        )
        assert result == mock_llm
    
    @patch('casefile_parser.LLMProviderManager.ChatCohere')
    def test_setup_cohere_llm(self, mock_cohere):
        """Test Cohere LLM setup."""
        mock_llm = Mock()
        mock_cohere.return_value = mock_llm
        
        manager = LLMProviderManager()
        result = manager._setup_cohere_llm()
        
        # Verify ChatCohere was called with correct parameters
        mock_cohere.assert_called_once_with(
            model="command-a-03-2025",  # Mapped model ID
            cohere_api_key="test-cohere-key",
            max_tokens=manager.max_tokens,
            temperature=manager.temperature
        )
        assert result == mock_llm
    
    def test_setup_llm_missing_api_key(self):
        """Test LLM setup failure when API key is missing."""
        with patch.dict(os.environ, {}, clear=True):
            manager = LLMProviderManager()
            
            with pytest.raises(ValueError, match="ANTHROPIC_API_KEY environment variable is required"):
                manager._setup_anthropic_llm()
            
            with pytest.raises(ValueError, match="OPENAI_API_KEY environment variable is required"):
                manager._setup_openai_llm()
            
            with pytest.raises(ValueError, match="COHERE_API_KEY environment variable is required"):
                manager._setup_cohere_llm()
    
    @patch('casefile_parser.LLMProviderManager.ChatAnthropic')
    def test_get_provider_preferred(self, mock_anthropic):
        """Test getting provider with preferred selection."""
        mock_llm = Mock()
        mock_anthropic.return_value = mock_llm
        
        manager = LLMProviderManager()
        result = manager.get_provider(preferred="anthropic")
        
        assert manager.current_provider == "anthropic"
        assert result == mock_llm
    
    @patch('casefile_parser.LLMProviderManager.ChatAnthropic')
    def test_get_provider_automatic_selection(self, mock_anthropic):
        """Test automatic provider selection (priority order)."""
        mock_llm = Mock()
        mock_anthropic.return_value = mock_llm
        
        manager = LLMProviderManager()
        result = manager.get_provider()
        
        # Should return first available provider (anthropic based on mocked API key)
        assert manager.current_provider == "anthropic"
        assert result == mock_llm
    
    def test_get_provider_no_providers_available(self):
        """Test get_provider when no providers are available."""
        # Test actual provider behavior
        # and all providers unavailable
        with patch.dict(os.environ, {}, clear=True):
            with patch('casefile_parser.LLMProviderManager.BEDROCK_AVAILABLE', False):
                with patch('casefile_parser.LLMProviderManager.ANTHROPIC_AVAILABLE', False):
                    with patch('casefile_parser.LLMProviderManager.OPENAI_AVAILABLE', False):
                        with patch('casefile_parser.LLMProviderManager.COHERE_AVAILABLE', False):
                            manager = LLMProviderManager()
                            manager.providers["bedrock"].import_available = False
                            manager.providers["anthropic"].import_available = False
                            manager.providers["openai"].import_available = False
                            manager.providers["cohere"].import_available = False
                            
                            with pytest.raises(RuntimeError, match="No LLM providers are available"):
                                manager.get_provider()
    
    @patch('casefile_parser.LLMProviderManager.ChatAnthropic')
    def test_provider_fallback(self, mock_anthropic):
        """Test provider fallback: Test automatic fallback on failure."""
        mock_llm = Mock()
        mock_anthropic.return_value = mock_llm
        
        manager = LLMProviderManager()
        # Prefer bedrock but it will fallback to anthropic since bedrock may not be configured  
        result = manager.get_provider(preferred="bedrock")
        
        # Should fallback to anthropic (first available)
        assert manager.current_provider == "anthropic"
        assert result == mock_llm
    
    @patch('casefile_parser.LLMProviderManager.ChatOpenAI')
    @patch('casefile_parser.LLMProviderManager.ChatAnthropic')
    def test_fallback_to_next_provider(self, mock_anthropic, mock_openai):
        """Test fallback to next provider in sequence."""
        mock_llm_anthropic = Mock()
        mock_anthropic.return_value = mock_llm_anthropic
        mock_llm_openai = Mock()
        mock_openai.return_value = mock_llm_openai
        
        manager = LLMProviderManager()
        # Set current provider to one that exists in available list
        manager.current_provider = "anthropic"
        
        result = manager.fallback_to_next_provider()
        
        # Should fallback to openai (next in priority after anthropic)
        assert manager.current_provider == "openai"
        assert result == mock_llm_openai
    
    def test_fallback_to_next_provider_none_available(self):
        """Test fallback when no more providers are available."""
        manager = LLMProviderManager()
        manager.current_provider = "cohere"  # Last in priority list
        
        result = manager.fallback_to_next_provider()
        assert result is None
    
    def test_get_provider_status(self):
        """Test comprehensive provider status reporting."""
        manager = LLMProviderManager()
        status = manager.get_provider_status()
        
        # Check that all expected providers are in status
        expected_providers = ["bedrock", "anthropic", "openai", "cohere"]
        for provider in expected_providers:
            assert provider in status
            assert "available" in status[provider]
            assert "import_available" in status[provider]
            assert "requires_api_key" in status[provider]
            assert "models" in status[provider]
            assert "current" in status[provider]
        
        # Check bedrock-specific status (no API key required)
        bedrock_status = status["bedrock"]
        assert bedrock_status["requires_api_key"] == False
        assert "api_key_present" not in bedrock_status
        
        # Check anthropic-specific status (API key required)
        anthropic_status = status["anthropic"]
        assert anthropic_status["requires_api_key"] == True
        assert "api_key_present" in anthropic_status
        assert "env_var" in anthropic_status
        assert anthropic_status["env_var"] == "ANTHROPIC_API_KEY"


class TestConvenienceFunctions:
    """Test suite for convenience functions."""
    
    def setup_method(self):
        """Set up test fixtures."""
        self.env_patcher = patch.dict(os.environ, {
            'ANTHROPIC_API_KEY': 'test-key'
        })
        self.env_patcher.start()
        
        self.import_patcher = patch('casefile_parser.LLMProviderManager.BEDROCK_AVAILABLE', True)
        self.import_patcher.start()
    
    def teardown_method(self):
        """Clean up after tests."""
        self.env_patcher.stop()
        self.import_patcher.stop()
    
    def test_create_default_provider_manager(self):
        """Test convenience function for creating default manager."""
        manager = create_default_provider_manager(
            model_id="test-model",
            temperature=0.5
        )
        
        assert isinstance(manager, LLMProviderManager)
        assert manager.model_id == "test-model"
        assert manager.temperature == 0.5
    
    def test_get_available_providers_function(self):
        """Test convenience function for getting available providers."""
        providers = get_available_providers()
        assert isinstance(providers, list)
        # At least one provider should be available (anthropic is mocked with API key)
        assert len(providers) > 0
        assert "anthropic" in providers


class TestProviderConfig:
    """Test suite for ProviderConfig dataclass."""
    
    def test_provider_config_creation(self):
        """Test ProviderConfig creation and attributes."""
        config = ProviderConfig(
            name="test_provider",
            models=["model1", "model2"],
            requires_api_key=True,
            env_var="TEST_API_KEY",
            import_available=True,
            import_error=None
        )
        
        assert config.name == "test_provider"
        assert config.models == ["model1", "model2"]
        assert config.requires_api_key == True
        assert config.env_var == "TEST_API_KEY"
        assert config.import_available == True
        assert config.import_error is None
    
    def test_provider_config_defaults(self):
        """Test ProviderConfig default values."""
        config = ProviderConfig(
            name="test_provider",
            models=["model1"],
            requires_api_key=False
        )
        
        assert config.env_var is None
        assert config.import_available == True
        assert config.import_error is None


if __name__ == "__main__":
    pytest.main([__file__])