"""
应用接口属性测试

**Feature: comprehensive-testing**
**Property 12: Backward compatibility preservation**
**Property 13: Command-line interface consistency**
**Validates: Requirements 8.1, 8.2, 8.3, 8.4, 8.5**

该模块使用属性测试验证应用接口的一致性和向后兼容性。
"""

import pytest
from hypothesis import given, strategies as st, settings, assume
from typing import Dict, Any
from unittest.mock import Mock, patch

from tests.framework.generators import PropertyTestGenerator
from silver_agent.config.config import SilverConfig
from silver_agent.agent import SilverAgent
from tests.application.test_application_startup import ApplicationStartupTester


@pytest.mark.property
@pytest.mark.application
class TestBackwardCompatibilityPreservation:
    """
    **Feature: comprehensive-testing, Property 12: Backward compatibility preservation**
    **Validates: Requirements 8.2**
    
    Property: For any configuration or interface change, the system should
    maintain backward compatibility with previous versions.
    """
    
    @given(
        config_params=st.fixed_dictionaries({
            'max_steps': st.integers(min_value=1, max_value=200),
            'device_id': st.one_of(st.none(), st.text(min_size=1, max_size=50)),
            'lang': st.sampled_from(["cn", "en"]),
            'verbose': st.booleans()
        })
    )
    @settings(max_examples=50)
    def test_config_backward_compatibility(self, config_params: Dict[str, Any]):
        """
        测试配置向后兼容性
        
        对于任何配置参数组合，系统应该保持向后兼容。
        """
        config = SilverConfig(**config_params)
        
        # 验证可以转换为旧格式
        agent_config = config.to_agent_config()
        model_config = config.to_model_config()
        
        # 验证转换后的配置有效
        assert agent_config is not None
        assert model_config is not None
        assert agent_config.max_steps == config_params['max_steps']
        assert agent_config.lang == config_params['lang']
    
    @given(
        old_configs=st.lists(
            st.fixed_dictionaries({
                'max_steps': st.integers(min_value=1, max_value=200),
                'lang': st.sampled_from(["cn", "en"])
            }),
            min_size=1,
            max_size=5
        )
    )
    @settings(max_examples=50)
    def test_multiple_config_compatibility(self, old_configs: list):
        """
        测试多个配置的兼容性
        
        对于任何旧配置列表，系统应该能够处理所有配置。
        """
        for old_config in old_configs:
            config = SilverConfig(
                max_steps=old_config['max_steps'],
                lang=old_config['lang']
            )
            
            # 验证可以转换
            agent_config = config.to_agent_config()
            assert agent_config.max_steps == old_config['max_steps']
            assert agent_config.lang == old_config['lang']


@pytest.mark.property
@pytest.mark.application
class TestCommandLineInterfaceConsistency:
    """
    **Feature: comprehensive-testing, Property 13: Command-line interface consistency**
    **Validates: Requirements 8.4**
    
    Property: For any command-line arguments, the CLI should maintain
    consistent behavior and validation.
    """
    
    @given(
        arg_combinations=st.lists(
            st.fixed_dictionaries({
                'max_steps': st.one_of(st.none(), st.integers(min_value=1, max_value=200)),
                'device_id': st.one_of(st.none(), st.text(min_size=1, max_size=50)),
                'lang': st.one_of(st.none(), st.sampled_from(["cn", "en"])),
                'voice': st.booleans(),
                'quiet': st.booleans()
            }),
            min_size=1,
            max_size=5
        )
    )
    @settings(max_examples=25, deadline=None)
    def test_cli_argument_consistency(self, arg_combinations: list):
        """
        测试CLI参数一致性
        
        对于任何参数组合，CLI应该一致地处理参数。
        """
        tester = ApplicationStartupTester()
        
        for args_dict in arg_combinations:
            # 清理None值
            clean_args = {k: v for k, v in args_dict.items() if v is not None}
            
            # 设置默认值
            clean_args.setdefault('max_steps', 100)
            clean_args.setdefault('lang', 'cn')
            clean_args.setdefault('verbose', not clean_args.get('quiet', False))
            clean_args.setdefault('base_url', 'https://open.bigmodel.cn/api/paas/v4')
            clean_args.setdefault('model', 'autoglm-phone')
            clean_args.setdefault('apikey', '')
            
            result = tester.test_startup_with_args(clean_args)
            
            # 验证启动成功
            assert result["success"] is True
            assert result["config"] is not None
    
    @given(
        configs=st.lists(
            PropertyTestGenerator.configuration_data(),
            min_size=1,
            max_size=5
        )
    )
    @settings(max_examples=25, deadline=None)
    def test_configuration_consistency_across_startups(self, configs: list):
        """
        测试跨启动的配置一致性
        
        对于任何配置列表，每次启动应该产生一致的结果。
        """
        tester = ApplicationStartupTester()
        
        for config_data in configs:
            # 创建配置
            config = SilverConfig(
                max_steps=config_data.get("max_steps", 100),
                lang=config_data.get("lang", "cn"),
                verbose=config_data.get("verbose", True)
            )
            
            # 测试启动
            result1 = tester.test_startup_with_config(config)
            result2 = tester.test_startup_with_config(config)
            
            # 验证结果一致
            assert result1["success"] == result2["success"]
            assert result1["agent_created"] == result2["agent_created"]
    
    @given(
        startup_scenarios=st.lists(
            st.fixed_dictionaries({
                'max_steps': st.integers(min_value=1, max_value=200),
                'lang': st.sampled_from(["cn", "en"]),
                'voice': st.booleans(),
                'device_id': st.one_of(st.none(), st.text(min_size=5, max_size=50))
            }),
            min_size=1,
            max_size=10
        )
    )
    @settings(max_examples=25, deadline=None)
    def test_startup_scenario_consistency(self, startup_scenarios: list):
        """
        测试启动场景一致性
        
        对于任何启动场景，系统应该一致地处理。
        """
        tester = ApplicationStartupTester()
        
        for scenario in startup_scenarios:
            # 构建参数字典
            args = {
                'max_steps': scenario['max_steps'],
                'lang': scenario['lang'],
                'voice': scenario['voice'],
                'device_id': scenario['device_id'],
                'verbose': True,
                'base_url': 'https://open.bigmodel.cn/api/paas/v4',
                'model': 'autoglm-phone',
                'apikey': 'test_key'
            }
            
            result = tester.test_startup_with_args(args)
            
            # 验证启动成功
            assert result["success"] is True
            assert result["config"].max_steps == scenario['max_steps']
            assert result["config"].lang == scenario['lang']
            assert result["config"].enable_voice_input == scenario['voice']
