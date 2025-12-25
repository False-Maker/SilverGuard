"""
配置组件单元测试

**Feature: comprehensive-testing**
**Validates: Requirements 4.1, 4.2, 4.3, 4.4, 4.5**

该模块测试SilverConfig及其子组件的创建、验证、环境变量加载和设备特定配置适配。
"""

import pytest
import os
from unittest.mock import Mock, patch, MagicMock
from typing import Dict, Any

from silver_agent.config.config import (
    SilverConfig, ASRConfig, SafetyPolicy, 
    DialectConfig, SeniorDialogConfig
)
from phone_agent.agent import AgentConfig
from phone_agent.model.client import ModelConfig


@pytest.mark.unit
@pytest.mark.config
class TestSilverConfigCreation:
    """测试SilverConfig创建和验证"""
    
    def test_default_config_creation(self):
        """测试默认配置创建"""
        config = SilverConfig()
        
        assert config.max_steps == 100
        assert config.lang == "cn"
        assert config.verbose is True
        assert config.enable_voice_input is True
        assert config.device_id is None
        assert config.system_prompt is not None
        
        # 验证子配置对象
        assert isinstance(config.asr_config, ASRConfig)
        assert isinstance(config.safety_policy, SafetyPolicy)
        assert isinstance(config.dialect_config, DialectConfig)
        assert isinstance(config.dialog_config, SeniorDialogConfig)
    
    def test_custom_config_creation(self):
        """测试自定义配置创建"""
        config = SilverConfig(
            max_steps=50,
            device_id="test_device_001",
            lang="en",
            verbose=False,
            base_url="http://localhost:8000/v1",
            api_key="test_api_key",
            model_name="test-model",
            enable_voice_input=False
        )
        
        assert config.max_steps == 50
        assert config.device_id == "test_device_001"
        assert config.lang == "en"
        assert config.verbose is False
        assert config.base_url == "http://localhost:8000/v1"
        assert config.api_key == "test_api_key"
        assert config.model_name == "test-model"
        assert config.enable_voice_input is False
    
    def test_config_to_agent_config(self):
        """测试配置转换为AgentConfig"""
        config = SilverConfig(
            max_steps=75,
            device_id="device_123",
            lang="cn",
            verbose=True
        )
        
        agent_config = config.to_agent_config()
        
        assert isinstance(agent_config, AgentConfig)
        assert agent_config.max_steps == 75
        assert agent_config.device_id == "device_123"
        assert agent_config.lang == "cn"
        assert agent_config.verbose is True
        assert agent_config.system_prompt == config.system_prompt
    
    def test_config_to_model_config(self):
        """测试配置转换为ModelConfig"""
        config = SilverConfig(
            base_url="https://api.example.com/v1",
            api_key="my_api_key",
            model_name="my-model",
            max_tokens=2000,
            temperature=0.7,
            top_p=0.9,
            frequency_penalty=0.3
        )
        
        model_config = config.to_model_config()
        
        assert isinstance(model_config, ModelConfig)
        assert model_config.base_url == "https://api.example.com/v1"
        assert model_config.api_key == "my_api_key"
        assert model_config.model_name == "my-model"
        assert model_config.max_tokens == 2000
        assert model_config.temperature == 0.7
        assert model_config.top_p == 0.9
        assert model_config.frequency_penalty == 0.3
    
    def test_config_post_init(self):
        """测试配置后初始化"""
        config = SilverConfig()
        
        # 验证system_prompt被初始化
        assert config.system_prompt is not None
        assert len(config.system_prompt) > 0
        
        # 验证dialect_config被附加到asr_config
        assert hasattr(config.asr_config, 'dialect_config')
        assert config.asr_config.dialect_config == config.dialect_config


@pytest.mark.unit
@pytest.mark.config
class TestASRConfigManagement:
    """测试ASR配置管理"""
    
    def test_asr_config_default_values(self):
        """测试ASR配置默认值"""
        config = SilverConfig()
        asr_config = config.asr_config
        
        assert asr_config.provider == "aliyun"
        assert asr_config.sample_rate == 16000
        assert asr_config.format == "pcm"
        assert asr_config.channels == 1
        assert asr_config.enable_punctuation is True
        assert asr_config.enable_dialect_detection is True
        assert asr_config.language == "zh-CN"
    
    def test_update_asr_config_valid(self):
        """测试更新有效的ASR配置"""
        config = SilverConfig()
        
        config.update_asr_config(
            provider="baidu",
            sample_rate=44100,
            language="en-US",
            enable_punctuation=False
        )
        
        assert config.asr_config.provider == "baidu"
        assert config.asr_config.sample_rate == 44100
        assert config.asr_config.language == "en-US"
        assert config.asr_config.enable_punctuation is False
    
    def test_update_asr_config_invalid_parameter(self):
        """测试更新无效的ASR配置参数"""
        config = SilverConfig()
        
        with pytest.raises(ValueError, match="Unknown ASR configuration parameter"):
            config.update_asr_config(invalid_parameter="value")
    
    def test_asr_config_dialect_support(self):
        """测试ASR配置方言支持"""
        config = SilverConfig()
        
        dialects = ["mandarin", "cantonese", "sichuanese"]
        config.update_asr_config(supported_dialects=dialects)
        
        assert config.asr_config.supported_dialects == dialects
        assert len(config.asr_config.supported_dialects) == 3


@pytest.mark.unit
@pytest.mark.config
class TestSafetyPolicyManagement:
    """测试安全策略配置管理"""
    
    def test_safety_policy_default_values(self):
        """测试安全策略默认值"""
        config = SilverConfig()
        safety = config.safety_policy
        
        assert safety.enable_payment_interception is True
        assert safety.enable_transfer_interception is True
        assert safety.enable_deletion_interception is True
        assert safety.require_confirmation_for_payment is True
        assert safety.confirmation_timeout == 30
    
    def test_update_safety_policy_valid(self):
        """测试更新有效的安全策略"""
        config = SilverConfig()
        
        config.update_safety_policy(
            enable_payment_interception=False,
            confirmation_timeout=60
        )
        
        assert config.safety_policy.enable_payment_interception is False
        assert config.safety_policy.confirmation_timeout == 60
    
    def test_update_safety_policy_invalid_parameter(self):
        """测试更新无效的安全策略参数"""
        config = SilverConfig()
        
        with pytest.raises(ValueError, match="Unknown safety policy parameter"):
            config.update_safety_policy(invalid_param="value")


@pytest.mark.unit
@pytest.mark.config
class TestDialectConfigManagement:
    """测试方言配置管理"""
    
    def test_dialect_config_default_values(self):
        """测试方言配置默认值"""
        config = SilverConfig()
        dialect_config = config.dialect_config
        
        assert dialect_config.enable_dialect_detection is True
        assert isinstance(dialect_config.supported_dialects, list)
        assert len(dialect_config.supported_dialects) > 0
        assert dialect_config.auto_normalize is True
    
    def test_update_dialect_config_valid(self):
        """测试更新有效的方言配置"""
        config = SilverConfig()
        
        new_dialects = ["mandarin", "cantonese"]
        config.update_dialect_config(
            enable_dialect_detection=False,
            supported_dialects=new_dialects,
            auto_normalize=False
        )
        
        assert config.dialect_config.enable_dialect_detection is False
        assert config.dialect_config.supported_dialects == new_dialects
        assert config.dialect_config.auto_normalize is False
    
    def test_update_dialect_config_invalid_parameter(self):
        """测试更新无效的方言配置参数"""
        config = SilverConfig()
        
        with pytest.raises(ValueError, match="Unknown dialect configuration parameter"):
            config.update_dialect_config(invalid_param="value")


@pytest.mark.unit
@pytest.mark.config
class TestDialogConfigManagement:
    """测试对话配置管理"""
    
    def test_dialog_config_default_values(self):
        """测试对话配置默认值"""
        config = SilverConfig()
        dialog_config = config.dialog_config
        
        assert dialog_config.enable_intent_clarification is True
        assert dialog_config.enable_confusion_detection is True
        assert dialog_config.max_clarification_rounds == 3
        assert dialog_config.friendly_response_style == "patient"
        assert dialog_config.enable_help_suggestions is True
    
    def test_update_dialog_config_valid(self):
        """测试更新有效的对话配置"""
        config = SilverConfig()
        
        config.update_dialog_config(
            enable_intent_clarification=False,
            max_clarification_rounds=5,
            friendly_response_style="simple"
        )
        
        assert config.dialog_config.enable_intent_clarification is False
        assert config.dialog_config.max_clarification_rounds == 5
        assert config.dialog_config.friendly_response_style == "simple"
    
    def test_update_dialog_config_invalid_parameter(self):
        """测试更新无效的对话配置参数"""
        config = SilverConfig()
        
        with pytest.raises(ValueError, match="Unknown dialog configuration parameter"):
            config.update_dialog_config(invalid_param="value")


@pytest.mark.unit
@pytest.mark.config
class TestEnvironmentVariableLoading:
    """测试环境变量加载"""
    
    def test_config_with_env_vars(self):
        """测试配置使用环境变量"""
        # 注意: SilverConfig目前不直接读取环境变量
        # 这里主要测试配置对象可以正常创建
        config = SilverConfig()
        assert config is not None
    
    def test_config_creation_with_custom_env_context(self):
        """测试在自定义环境上下文中的配置创建"""
        with patch.dict(os.environ, {
            'TEST_CONFIG_VAR': 'test_value'
        }, clear=False):
            config = SilverConfig()
            # 验证配置可以正常创建，即使环境变量存在
            assert config is not None
            assert config.asr_config is not None


@pytest.mark.unit
@pytest.mark.config
class TestDeviceSpecificConfiguration:
    """测试设备特定配置适配"""
    
    def test_config_with_device_id(self):
        """测试带设备ID的配置"""
        device_id = "android_device_001"
        config = SilverConfig(device_id=device_id)
        
        agent_config = config.to_agent_config()
        assert agent_config.device_id == device_id
    
    def test_config_language_settings(self):
        """测试配置语言设置"""
        # 测试中文配置
        config_cn = SilverConfig(lang="cn")
        assert config_cn.lang == "cn"
        assert config_cn.system_prompt is not None
        
        # 测试英文配置
        config_en = SilverConfig(lang="en")
        assert config_en.lang == "en"
        assert config_en.system_prompt is not None
    
    def test_config_platform_independence(self):
        """测试配置的平台独立性"""
        # 配置应该独立于平台
        config = SilverConfig()
        
        # 验证配置对象不依赖于特定平台
        assert config.asr_config is not None
        assert config.safety_policy is not None
        
        # 可以在不同平台使用相同配置
        agent_config = config.to_agent_config()
        model_config = config.to_model_config()
        assert agent_config is not None
        assert model_config is not None


@pytest.mark.unit
@pytest.mark.config
class TestConfigurationErrorHandling:
    """测试配置错误处理和回退"""
    
    def test_invalid_asr_provider_update(self):
        """测试无效ASR提供商更新处理"""
        config = SilverConfig()
        
        # 即使提供无效值，应该能够设置（由运行时验证）
        config.update_asr_config(provider="unknown_provider")
        assert config.asr_config.provider == "unknown_provider"
    
    def test_config_update_with_none_values(self):
        """测试使用None值更新配置"""
        config = SilverConfig()
        
        # 某些字段可能接受None
        config.update_asr_config(access_key_id="")
        assert config.asr_config.access_key_id == ""
    
    def test_multiple_config_updates(self):
        """测试多次配置更新"""
        config = SilverConfig()
        
        # 第一次更新
        config.update_asr_config(provider="baidu", sample_rate=22050)
        assert config.asr_config.provider == "baidu"
        assert config.asr_config.sample_rate == 22050
        
        # 第二次更新
        config.update_asr_config(provider="aliyun", sample_rate=44100)
        assert config.asr_config.provider == "aliyun"
        assert config.asr_config.sample_rate == 44100
        
        # 验证之前的设置被覆盖
        assert config.asr_config.provider != "baidu"
    
    def test_config_state_preservation(self):
        """测试配置状态保持"""
        config = SilverConfig()
        original_max_steps = config.max_steps
        original_provider = config.asr_config.provider
        
        # 更新ASR配置不应该影响其他配置
        config.update_asr_config(provider="openai")
        
        assert config.max_steps == original_max_steps
        assert config.asr_config.provider == "openai"
        assert config.asr_config.provider != original_provider
