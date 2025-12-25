"""
配置测试工具和环境变量测试框架

**Feature: comprehensive-testing**
**Validates: Requirements 4.1, 4.2, 4.3, 4.4, 4.5**

该模块提供配置测试工具、环境变量测试框架和多平台配置验证功能。
"""

import pytest
import os
import tempfile
import json
from typing import Dict, Any, Optional
from unittest.mock import Mock, patch
from pathlib import Path

from silver_agent.config.config import SilverConfig, ASRConfig


class ConfigurationTester:
    """
    配置测试器
    
    提供配置测试的工具方法，包括环境变量测试、配置验证和错误处理测试。
    """
    
    def __init__(self):
        """初始化配置测试器"""
        self.test_configs: list[SilverConfig] = []
        self.env_var_backup: Dict[str, Optional[str]] = {}
    
    def save_env_vars(self, env_vars: list[str]) -> None:
        """
        保存环境变量备份
        
        Args:
            env_vars: 要备份的环境变量列表
        """
        for var in env_vars:
            self.env_var_backup[var] = os.environ.get(var)
    
    def restore_env_vars(self) -> None:
        """恢复环境变量"""
        for var, value in self.env_var_backup.items():
            if value is None:
                os.environ.pop(var, None)
            else:
                os.environ[var] = value
        self.env_var_backup.clear()
    
    def create_test_config(self, **kwargs) -> SilverConfig:
        """
        创建测试配置
        
        Args:
            **kwargs: 配置参数
            
        Returns:
            创建的SilverConfig实例
        """
        config = SilverConfig(**kwargs)
        self.test_configs.append(config)
        return config
    
    def validate_config_structure(self, config: SilverConfig) -> bool:
        """
        验证配置结构
        
        Args:
            config: 要验证的配置
            
        Returns:
            验证是否通过
        """
        try:
            # 验证主配置属性
            assert hasattr(config, 'max_steps')
            assert hasattr(config, 'lang')
            assert hasattr(config, 'verbose')
            
            # 验证子配置对象
            assert hasattr(config, 'asr_config')
            assert hasattr(config, 'safety_policy')
            assert hasattr(config, 'dialect_config')
            assert hasattr(config, 'dialog_config')
            
            # 验证转换方法
            agent_config = config.to_agent_config()
            model_config = config.to_model_config()
            assert agent_config is not None
            assert model_config is not None
            
            return True
        except (AssertionError, AttributeError):
            return False
    
    def test_config_with_env_context(self, env_vars: Dict[str, str], **config_kwargs) -> SilverConfig:
        """
        在环境变量上下文中测试配置
        
        Args:
            env_vars: 环境变量字典
            **config_kwargs: 配置参数
            
        Returns:
            创建的配置对象
        """
        # 保存原始环境变量
        self.save_env_vars(list(env_vars.keys()))
        
        # 设置环境变量
        for key, value in env_vars.items():
            os.environ[key] = value
        
        try:
            # 创建配置
            config = self.create_test_config(**config_kwargs)
            return config
        finally:
            # 恢复环境变量
            self.restore_env_vars()
    
    def test_config_validation(self, config: SilverConfig) -> Dict[str, Any]:
        """
        测试配置验证
        
        Args:
            config: 要验证的配置
            
        Returns:
            验证结果字典
        """
        results = {
            'structure_valid': self.validate_config_structure(config),
            'asr_config_valid': isinstance(config.asr_config, ASRConfig),
            'conversion_valid': False,
            'errors': []
        }
        
        try:
            # 测试配置转换
            agent_config = config.to_agent_config()
            model_config = config.to_model_config()
            results['conversion_valid'] = (agent_config is not None and model_config is not None)
        except Exception as e:
            results['errors'].append(f"Conversion error: {str(e)}")
        
        return results


class EnvironmentVariableTester:
    """
    环境变量测试器
    
    测试环境变量加载和解析。
    """
    
    @staticmethod
    def test_env_var_loading(env_var_name: str, expected_value: str) -> bool:
        """
        测试环境变量加载
        
        Args:
            env_var_name: 环境变量名称
            expected_value: 期望的值
            
        Returns:
            测试是否通过
        """
        os.environ[env_var_name] = expected_value
        try:
            actual_value = os.environ.get(env_var_name)
            return actual_value == expected_value
        finally:
            os.environ.pop(env_var_name, None)
    
    @staticmethod
    def test_env_var_parsing(env_var_name: str, value: str, parser_func: callable) -> Any:
        """
        测试环境变量解析
        
        Args:
            env_var_name: 环境变量名称
            value: 环境变量值
            parser_func: 解析函数
            
        Returns:
            解析结果
        """
        os.environ[env_var_name] = value
        try:
            return parser_func(os.environ.get(env_var_name))
        finally:
            os.environ.pop(env_var_name, None)
    
    @staticmethod
    def create_test_env_file(env_vars: Dict[str, str], filepath: str) -> None:
        """
        创建测试环境变量文件
        
        Args:
            env_vars: 环境变量字典
            filepath: 文件路径
        """
        with open(filepath, 'w') as f:
            for key, value in env_vars.items():
                f.write(f"{key}={value}\n")


class MultiPlatformConfigValidator:
    """
    多平台配置验证器
    
    验证配置在不同平台上的兼容性。
    """
    
    @staticmethod
    def validate_platform_config(config: SilverConfig, platform: str) -> Dict[str, bool]:
        """
        验证特定平台的配置
        
        Args:
            config: 配置对象
            platform: 平台名称 ("android", "harmonyos", "ios")
            
        Returns:
            验证结果字典
        """
        results = {
            'config_valid': config is not None,
            'asr_config_valid': config.asr_config is not None,
            'safety_config_valid': config.safety_policy is not None,
            'agent_config_compatible': False,
            'model_config_compatible': False
        }
        
        try:
            # 验证配置转换兼容性
            agent_config = config.to_agent_config()
            model_config = config.to_model_config()
            results['agent_config_compatible'] = agent_config is not None
            results['model_config_compatible'] = model_config is not None
        except Exception:
            pass
        
        return results
    
    @staticmethod
    def validate_cross_platform_consistency(configs: Dict[str, SilverConfig]) -> bool:
        """
        验证跨平台配置一致性
        
        Args:
            configs: 平台到配置的映射
            
        Returns:
            是否一致
        """
        if not configs:
            return False
        
        # 获取第一个配置作为参考
        reference_config = next(iter(configs.values()))
        reference_provider = reference_config.asr_config.provider
        reference_lang = reference_config.lang
        
        # 验证所有配置的关键属性一致
        for platform, config in configs.items():
            if config.asr_config.provider != reference_provider:
                return False
            if config.lang != reference_lang:
                return False
        
        return True


@pytest.mark.unit
@pytest.mark.config
class TestConfigurationUtilities:
    """测试配置工具类"""
    
    def test_configuration_tester_creation(self):
        """测试配置测试器创建"""
        tester = ConfigurationTester()
        assert tester.test_configs == []
        assert tester.env_var_backup == {}
    
    def test_configuration_tester_create_config(self):
        """测试配置测试器创建配置"""
        tester = ConfigurationTester()
        config = tester.create_test_config(max_steps=50, lang="en")
        
        assert len(tester.test_configs) == 1
        assert config.max_steps == 50
        assert config.lang == "en"
    
    def test_configuration_tester_validate_structure(self):
        """测试配置结构验证"""
        tester = ConfigurationTester()
        config = tester.create_test_config()
        
        assert tester.validate_config_structure(config) is True
    
    def test_env_var_tester_loading(self):
        """测试环境变量加载"""
        tester = EnvironmentVariableTester()
        assert tester.test_env_var_loading("TEST_VAR", "test_value") is True
    
    def test_multi_platform_validator(self):
        """测试多平台验证器"""
        validator = MultiPlatformConfigValidator()
        config = SilverConfig()
        
        results = validator.validate_platform_config(config, "android")
        assert results['config_valid'] is True
        assert results['asr_config_valid'] is True
        assert results['agent_config_compatible'] is True
        assert results['model_config_compatible'] is True


@pytest.mark.unit
@pytest.mark.config
class TestEnvironmentVariableFramework:
    """测试环境变量测试框架"""
    
    def test_env_var_parsing_string(self):
        """测试环境变量字符串解析"""
        tester = EnvironmentVariableTester()
        
        def string_parser(value: str) -> str:
            return value.strip()
        
        result = tester.test_env_var_parsing("TEST_STR", "  test  ", string_parser)
        assert result == "test"
    
    def test_env_var_parsing_int(self):
        """测试环境变量整数解析"""
        tester = EnvironmentVariableTester()
        
        def int_parser(value: str) -> int:
            return int(value)
        
        result = tester.test_env_var_parsing("TEST_INT", "123", int_parser)
        assert result == 123
    
    def test_env_var_file_creation(self):
        """测试环境变量文件创建"""
        tester = EnvironmentVariableTester()
        
        with tempfile.NamedTemporaryFile(mode='w', delete=False, suffix='.env') as f:
            filepath = f.name
        
        try:
            env_vars = {
                'TEST_VAR1': 'value1',
                'TEST_VAR2': 'value2'
            }
            tester.create_test_env_file(env_vars, filepath)
            
            # 验证文件存在且内容正确
            assert os.path.exists(filepath)
            with open(filepath, 'r') as f:
                content = f.read()
                assert 'TEST_VAR1=value1' in content
                assert 'TEST_VAR2=value2' in content
        finally:
            if os.path.exists(filepath):
                os.unlink(filepath)


@pytest.mark.unit
@pytest.mark.config
class TestMultiPlatformValidation:
    """测试多平台配置验证"""
    
    def test_platform_config_validation_android(self):
        """测试Android平台配置验证"""
        validator = MultiPlatformConfigValidator()
        config = SilverConfig()
        
        results = validator.validate_platform_config(config, "android")
        assert results['config_valid'] is True
    
    def test_platform_config_validation_ios(self):
        """测试iOS平台配置验证"""
        validator = MultiPlatformConfigValidator()
        config = SilverConfig()
        
        results = validator.validate_platform_config(config, "ios")
        assert results['config_valid'] is True
    
    def test_platform_config_validation_harmonyos(self):
        """测试HarmonyOS平台配置验证"""
        validator = MultiPlatformConfigValidator()
        config = SilverConfig()
        
        results = validator.validate_platform_config(config, "harmonyos")
        assert results['config_valid'] is True
    
    def test_cross_platform_consistency_valid(self):
        """测试有效的跨平台一致性"""
        validator = MultiPlatformConfigValidator()
        
        configs = {
            "android": SilverConfig(lang="cn", asr_config=ASRConfig(provider="aliyun")),
            "ios": SilverConfig(lang="cn", asr_config=ASRConfig(provider="aliyun")),
            "harmonyos": SilverConfig(lang="cn", asr_config=ASRConfig(provider="aliyun"))
        }
        
        assert validator.validate_cross_platform_consistency(configs) is True
    
    def test_cross_platform_consistency_invalid(self):
        """测试无效的跨平台一致性"""
        validator = MultiPlatformConfigValidator()
        
        configs = {
            "android": SilverConfig(lang="cn", asr_config=ASRConfig(provider="aliyun")),
            "ios": SilverConfig(lang="en", asr_config=ASRConfig(provider="baidu"))
        }
        
        assert validator.validate_cross_platform_consistency(configs) is False
