"""
应用启动测试

**Feature: comprehensive-testing**
**Validates: Requirements 8.1, 8.2, 8.3, 8.4, 8.5**

该模块测试应用启动、配置初始化和启动工具。
"""

import pytest
import sys
import os
from unittest.mock import Mock, patch, MagicMock
from io import StringIO

from silver_agent.config.config import SilverConfig
from silver_agent.agent import SilverAgent


class ApplicationStartupTester:
    """
    应用启动测试器
    
    测试应用启动流程和配置初始化。
    """
    
    def __init__(self):
        """初始化应用启动测试器"""
        self.startup_results: list = []
    
    def test_startup_with_config(self, config: SilverConfig) -> dict:
        """
        测试使用配置启动
        
        Args:
            config: SilverConfig配置对象
            
        Returns:
            启动测试结果
        """
        try:
            # 创建agent（不实际运行）
            agent = SilverAgent(config=config)
            
            return {
                "success": True,
                "agent_created": agent is not None,
                "config_valid": config is not None
            }
        except Exception as e:
            return {
                "success": False,
                "error": str(e),
                "agent_created": False
            }
    
    def test_startup_with_args(self, args_dict: dict) -> dict:
        """
        测试使用参数启动
        
        Args:
            args_dict: 参数字典
            
        Returns:
            启动测试结果
        """
        try:
            # 从参数创建配置
            config = SilverConfig(
                max_steps=args_dict.get('max_steps', 100),
                device_id=args_dict.get('device_id'),
                lang=args_dict.get('lang', 'cn'),
                verbose=args_dict.get('verbose', True),
                base_url=args_dict.get('base_url', 'https://open.bigmodel.cn/api/paas/v4'),
                model_name=args_dict.get('model', 'autoglm-phone'),
                api_key=args_dict.get('apikey', ''),
                enable_voice_input=args_dict.get('voice', False)
            )
            
            # 创建agent
            agent = SilverAgent(config=config)
            
            return {
                "success": True,
                "config": config,
                "agent": agent
            }
        except Exception as e:
            return {
                "success": False,
                "error": str(e)
            }


@pytest.mark.unit
@pytest.mark.application
class TestApplicationStartup:
    """测试应用启动"""
    
    def test_silver_agent_startup_with_default_config(self):
        """测试使用默认配置启动Silver Agent"""
        config = SilverConfig()
        tester = ApplicationStartupTester()
        
        result = tester.test_startup_with_config(config)
        assert result["success"] is True
        assert result["agent_created"] is True
    
    def test_silver_agent_startup_with_custom_config(self):
        """测试使用自定义配置启动Silver Agent"""
        config = SilverConfig(
            max_steps=50,
            device_id="test_device",
            lang="en",
            verbose=False
        )
        tester = ApplicationStartupTester()
        
        result = tester.test_startup_with_config(config)
        assert result["success"] is True
    
    def test_startup_with_args_dict(self):
        """测试使用参数字典启动"""
        tester = ApplicationStartupTester()
        
        args = {
            'max_steps': 75,
            'device_id': 'device_123',
            'lang': 'cn',
            'verbose': True,
            'voice': False
        }
        
        result = tester.test_startup_with_args(args)
        assert result["success"] is True
        assert result["config"] is not None
        assert result["agent"] is not None
    
    def test_startup_with_voice_enabled(self):
        """测试启用语音输入的启动"""
        tester = ApplicationStartupTester()
        
        args = {
            'voice': True,
            'max_steps': 100
        }
        
        result = tester.test_startup_with_args(args)
        assert result["success"] is True
        assert result["config"].enable_voice_input is True
    
    def test_startup_configuration_validation(self):
        """测试启动配置验证"""
        config = SilverConfig()
        
        # 验证配置对象有效
        assert config is not None
        assert config.max_steps > 0
        assert config.lang in ["cn", "en"]
        assert config.asr_config is not None
        assert config.safety_policy is not None


@pytest.mark.unit
@pytest.mark.application
class TestBackwardCompatibility:
    """测试向后兼容性"""
    
    def test_silver_config_to_agent_config_compatibility(self):
        """测试SilverConfig到AgentConfig的兼容性"""
        config = SilverConfig()
        agent_config = config.to_agent_config()
        
        # 验证转换后的配置有效
        assert agent_config is not None
        assert agent_config.max_steps == config.max_steps
        assert agent_config.lang == config.lang
    
    def test_silver_config_to_model_config_compatibility(self):
        """测试SilverConfig到ModelConfig的兼容性"""
        config = SilverConfig()
        model_config = config.to_model_config()
        
        # 验证转换后的配置有效
        assert model_config is not None
        assert model_config.base_url == config.base_url
        assert model_config.model_name == config.model_name
    
    def test_configuration_backward_compatibility(self):
        """测试配置向后兼容性"""
        # 测试旧版本配置参数仍然有效
        config = SilverConfig(
            max_steps=100,
            device_id=None,
            lang="cn"
        )
        
        # 验证可以转换为兼容格式
        agent_config = config.to_agent_config()
        model_config = config.to_model_config()
        
        assert agent_config is not None
        assert model_config is not None
