"""
配置错误处理和回退测试

**Feature: comprehensive-testing**
**Validates: Requirements 4.1, 4.2, 4.3, 4.4, 4.5**

该模块测试配置的错误处理机制和回退策略。
"""

import pytest
from unittest.mock import Mock, patch
from typing import Dict, Any

from silver_agent.config.config import (
    SilverConfig, ASRConfig, SafetyPolicy, 
    DialectConfig, SeniorDialogConfig
)


@pytest.mark.unit
@pytest.mark.config
class TestConfigurationErrorHandling:
    """测试配置错误处理"""
    
    def test_invalid_asr_provider_parameter(self):
        """测试无效的ASR配置参数"""
        config = SilverConfig()
        
        with pytest.raises(ValueError, match="Unknown ASR configuration parameter"):
            config.update_asr_config(invalid_parameter_name="value")
    
    def test_invalid_safety_policy_parameter(self):
        """测试无效的安全策略参数"""
        config = SilverConfig()
        
        with pytest.raises(ValueError, match="Unknown safety policy parameter"):
            config.update_safety_policy(invalid_parameter="value")
    
    def test_invalid_dialect_config_parameter(self):
        """测试无效的方言配置参数"""
        config = SilverConfig()
        
        with pytest.raises(ValueError, match="Unknown dialect configuration parameter"):
            config.update_dialect_config(invalid_param="value")
    
    def test_invalid_dialog_config_parameter(self):
        """测试无效的对话配置参数"""
        config = SilverConfig()
        
        with pytest.raises(ValueError, match="Unknown dialog configuration parameter"):
            config.update_dialog_config(invalid_param="value")
    
    def test_config_update_with_none_handling(self):
        """测试配置更新时的None值处理"""
        config = SilverConfig()
        
        # 某些字段可以接受空字符串
        config.update_asr_config(access_key_id="")
        assert config.asr_config.access_key_id == ""
        
        config.update_asr_config(app_key="")
        assert config.asr_config.app_key == ""
    
    def test_config_update_with_extreme_values(self):
        """测试配置更新时的极端值处理"""
        config = SilverConfig()
        
        # 测试极端但可能有效的值
        config.update_asr_config(sample_rate=48000)  # 高采样率
        assert config.asr_config.sample_rate == 48000
        
        config.update_asr_config(sample_rate=8000)  # 低采样率
        assert config.asr_config.sample_rate == 8000
        
        # 测试超时值
        config.update_safety_policy(confirmation_timeout=300)  # 5分钟
        assert config.safety_policy.confirmation_timeout == 300
        
        config.update_safety_policy(confirmation_timeout=5)  # 5秒
        assert config.safety_policy.confirmation_timeout == 5


@pytest.mark.unit
@pytest.mark.config
class TestConfigurationFallback:
    """测试配置回退机制"""
    
    def test_default_config_fallback(self):
        """测试默认配置回退"""
        # 创建不提供任何参数的配置，应该使用默认值
        config = SilverConfig()
        
        # 验证默认值
        assert config.max_steps == 100
        assert config.lang == "cn"
        assert config.verbose is True
        assert config.asr_config.provider == "aliyun"
        assert config.safety_policy.enable_payment_interception is True
    
    def test_partial_config_update_fallback(self):
        """测试部分配置更新时的回退"""
        config = SilverConfig()
        original_provider = config.asr_config.provider
        original_sample_rate = config.asr_config.sample_rate
        
        # 只更新部分ASR配置
        config.update_asr_config(provider="baidu")
        
        # 验证未更新的字段保持原值
        assert config.asr_config.provider == "baidu"
        assert config.asr_config.sample_rate == original_sample_rate  # 应该保持默认值
    
    def test_config_resilience_on_error(self):
        """测试配置在错误后的恢复能力"""
        config = SilverConfig()
        original_state = {
            'provider': config.asr_config.provider,
            'sample_rate': config.asr_config.sample_rate
        }
        
        # 尝试无效更新
        try:
            config.update_asr_config(invalid_param="value")
        except ValueError:
            pass  # 预期的错误
        
        # 验证配置状态未受影响
        assert config.asr_config.provider == original_state['provider']
        assert config.asr_config.sample_rate == original_state['sample_rate']
        
        # 验证可以继续正常更新
        config.update_asr_config(provider="openai")
        assert config.asr_config.provider == "openai"


@pytest.mark.unit
@pytest.mark.config
class TestConfigurationValidation:
    """测试配置验证"""
    
    def test_config_structure_validation(self):
        """测试配置结构验证"""
        config = SilverConfig()
        
        # 验证所有必需的子配置对象存在
        assert hasattr(config, 'asr_config')
        assert hasattr(config, 'safety_policy')
        assert hasattr(config, 'dialect_config')
        assert hasattr(config, 'dialog_config')
        
        # 验证子配置对象类型
        assert isinstance(config.asr_config, ASRConfig)
        assert isinstance(config.safety_policy, SafetyPolicy)
        assert isinstance(config.dialect_config, DialectConfig)
        assert isinstance(config.dialog_config, SeniorDialogConfig)
    
    def test_config_conversion_validation(self):
        """测试配置转换验证"""
        config = SilverConfig()
        
        # 验证可以转换为AgentConfig和ModelConfig
        agent_config = config.to_agent_config()
        model_config = config.to_model_config()
        
        assert agent_config is not None
        assert model_config is not None
        
        # 验证转换后的配置属性一致
        assert agent_config.max_steps == config.max_steps
        assert agent_config.lang == config.lang
        assert model_config.base_url == config.base_url
        assert model_config.api_key == config.api_key
    
    def test_config_immutability_on_failed_update(self):
        """测试配置更新失败时的不变性"""
        config = SilverConfig()
        original_asr_provider = config.asr_config.provider
        original_safety_enabled = config.safety_policy.enable_payment_interception
        
        # 尝试无效更新
        try:
            config.update_asr_config(invalid_field="value")
        except ValueError:
            pass
        
        try:
            config.update_safety_policy(invalid_field="value")
        except ValueError:
            pass
        
        # 验证配置未改变
        assert config.asr_config.provider == original_asr_provider
        assert config.safety_policy.enable_payment_interception == original_safety_enabled


@pytest.mark.unit
@pytest.mark.config
class TestConfigurationEdgeCases:
    """测试配置边界情况"""
    
    def test_empty_string_values(self):
        """测试空字符串值"""
        config = SilverConfig()
        
        # 某些字段可能接受空字符串
        config.update_asr_config(access_key_id="")
        config.update_asr_config(access_key_secret="")
        config.update_asr_config(app_key="")
        
        assert config.asr_config.access_key_id == ""
        assert config.asr_config.access_key_secret == ""
        assert config.asr_config.app_key == ""
    
    def test_zero_values(self):
        """测试零值"""
        config = SilverConfig()
        
        # 某些数值字段可能接受0（虽然可能不是有效值，但不应该崩溃）
        # 注意：实际使用中可能需要验证
        config.update_safety_policy(confirmation_timeout=0)
        assert config.safety_policy.confirmation_timeout == 0
    
    def test_negative_values(self):
        """测试负数值"""
        config = SilverConfig()
        
        # 某些数值字段可能接受负值（虽然不合理，但不应该崩溃）
        config.update_safety_policy(confirmation_timeout=-1)
        assert config.safety_policy.confirmation_timeout == -1
    
    def test_very_large_values(self):
        """测试非常大的值"""
        config = SilverConfig()
        
        # 测试非常大的数值
        config.update_safety_policy(confirmation_timeout=999999)
        assert config.safety_policy.confirmation_timeout == 999999
    
    def test_special_characters_in_strings(self):
        """测试字符串中的特殊字符"""
        config = SilverConfig()
        
        # 测试包含特殊字符的字符串
        special_chars = "!@#$%^&*()_+-=[]{}|;:,.<>?"
        config.update_asr_config(access_key_id=special_chars)
        assert config.asr_config.access_key_id == special_chars
    
    def test_unicode_characters(self):
        """测试Unicode字符"""
        config = SilverConfig()
        
        # 测试Unicode字符
        unicode_text = "测试中文配置"
        config.update_asr_config(app_key=unicode_text)
        assert config.asr_config.app_key == unicode_text


@pytest.mark.unit
@pytest.mark.config
class TestConfigurationRecovery:
    """测试配置恢复机制"""
    
    def test_sequential_updates_recovery(self):
        """测试连续更新后的恢复"""
        config = SilverConfig()
        
        # 执行一系列更新
        config.update_asr_config(provider="baidu")
        config.update_asr_config(provider="aliyun")
        config.update_safety_policy(enable_payment_interception=False)
        config.update_safety_policy(enable_payment_interception=True)
        
        # 验证最终状态
        assert config.asr_config.provider == "aliyun"
        assert config.safety_policy.enable_payment_interception is True
    
    def test_mixed_valid_invalid_updates(self):
        """测试混合有效和无效更新"""
        config = SilverConfig()
        original_provider = config.asr_config.provider
        
        # 先执行有效更新
        config.update_asr_config(provider="openai")
        assert config.asr_config.provider == "openai"
        
        # 尝试无效更新（应该失败但不影响之前的状态）
        try:
            config.update_asr_config(invalid_param="value")
        except ValueError:
            pass
        
        # 验证之前的有效更新仍然有效
        assert config.asr_config.provider == "openai"
        
        # 再次执行有效更新
        config.update_asr_config(provider="baidu")
        assert config.asr_config.provider == "baidu"
