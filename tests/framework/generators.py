"""
Property test generators for SilverGuard testing.

This module provides smart generators for domain-specific data types used in
property-based testing, including voice commands, device interactions,
configuration data, and constraint-based generation.
"""

import random
import string
from typing import Any, Dict, List, Optional, Tuple, Union
from hypothesis import strategies as st
from hypothesis.strategies import SearchStrategy
from dataclasses import dataclass


@dataclass
class DeviceInteraction:
    """Model for device interaction testing."""
    
    platform: str  # "android", "harmonyos", "ios"
    action_type: str  # "tap", "swipe", "type", "screenshot"
    coordinates: Optional[Tuple[int, int]] = None
    text_input: Optional[str] = None
    expected_result: Optional[str] = None
    
    # Timing information
    execution_time_ms: float = 0.0
    success: bool = False


class PropertyTestGenerator:
    """
    Generates random test data for property-based tests with smart constraints.
    
    This class provides generators for domain-specific data types that ensure
    comprehensive input space coverage while respecting realistic constraints.
    """
    
    @staticmethod
    def platforms() -> SearchStrategy[str]:
        """Generate valid platform names."""
        return st.sampled_from(["android", "harmonyos", "ios"])
    
    @staticmethod
    def coordinates(max_width: int = 1920, max_height: int = 1080) -> SearchStrategy[Tuple[int, int]]:
        """
        Generate valid screen coordinates.
        
        Args:
            max_width: Maximum screen width.
            max_height: Maximum screen height.
            
        Returns:
            Strategy generating (x, y) coordinate tuples.
        """
        return st.tuples(
            st.integers(min_value=0, max_value=max_width),
            st.integers(min_value=0, max_value=max_height)
        )
    
    @staticmethod
    def device_actions() -> SearchStrategy[str]:
        """Generate valid device action types."""
        return st.sampled_from([
            "tap", "double_tap", "long_press", "swipe", 
            "type_text", "clear_text", "screenshot", 
            "back", "home", "launch_app"
        ])
    
    @staticmethod
    def device_interactions() -> SearchStrategy[DeviceInteraction]:
        """
        Generate realistic device interaction scenarios.
        
        Returns:
            Strategy generating DeviceInteraction instances.
        """
        return st.builds(
            DeviceInteraction,
            platform=PropertyTestGenerator.platforms(),
            action_type=PropertyTestGenerator.device_actions(),
            coordinates=st.one_of(
                st.none(),
                PropertyTestGenerator.coordinates()
            ),
            text_input=st.one_of(
                st.none(),
                st.text(min_size=1, max_size=100, alphabet=st.characters(
                    whitelist_categories=('Lu', 'Ll', 'Nd', 'Zs'),
                    blacklist_characters='\x00\x01\x02\x03\x04\x05\x06\x07\x08\x0b\x0c\x0e\x0f'
                ))
            ),
            expected_result=st.one_of(st.none(), st.text(max_size=200)),
            execution_time_ms=st.floats(min_value=0.0, max_value=5000.0),
            success=st.booleans()
        )
    
    @staticmethod
    def voice_commands() -> SearchStrategy[str]:
        """
        Generate realistic voice commands for testing.
        
        Returns:
            Strategy generating voice command strings.
        """
        # Common voice command patterns
        command_templates = [
            "打开{app}",
            "发送消息给{contact}",
            "搜索{query}",
            "播放{content}",
            "设置{setting}为{value}",
            "帮我{action}",
            "我想{action}",
            "请{action}",
            "{action}一下",
        ]
        
        apps = ["微信", "支付宝", "抖音", "淘宝", "QQ", "百度", "地图"]
        contacts = ["张三", "李四", "王五", "妈妈", "爸爸", "老板", "朋友"]
        queries = ["天气", "新闻", "音乐", "视频", "美食", "购物"]
        actions = ["打电话", "发短信", "拍照", "录音", "导航", "支付"]
        settings = ["音量", "亮度", "铃声", "壁纸", "字体"]
        values = ["大", "小", "高", "低", "开", "关"]
        
        def generate_command():
            template = random.choice(command_templates)
            replacements = {
                'app': random.choice(apps),
                'contact': random.choice(contacts),
                'query': random.choice(queries),
                'action': random.choice(actions),
                'setting': random.choice(settings),
                'value': random.choice(values),
                'content': random.choice(queries)
            }
            
            # Replace placeholders in template
            command = template
            for key, value in replacements.items():
                command = command.replace(f'{{{key}}}', value)
            
            return command
        
        return st.builds(generate_command)
    
    @staticmethod
    def dialect_variations() -> SearchStrategy[Dict[str, str]]:
        """
        Generate dialect variations of standard commands.
        
        Returns:
            Strategy generating dialect mapping dictionaries.
        """
        dialect_mappings = {
            "mandarin": {
                "我": "我", "你": "你", "他": "他", "的": "的", "了": "了", "在": "在"
            },
            "cantonese": {
                "我": "我", "你": "你", "他": "佢", "的": "嘅", "了": "咗", "在": "喺"
            },
            "sichuanese": {
                "我": "我", "你": "你", "他": "他", "很": "巴适", "好": "安逸", "什么": "啥子"
            },
            "shanghainese": {
                "我": "我", "你": "侬", "他": "伊", "什么": "啥", "这个": "搿个", "那个": "嗰个"
            }
        }
        
        return st.sampled_from(list(dialect_mappings.values()))
    
    @staticmethod
    def asr_providers() -> SearchStrategy[str]:
        """Generate valid ASR provider names."""
        return st.sampled_from(["aliyun", "baidu", "openai", "tingwu", "xunfei"])
    
    @staticmethod
    def configuration_data() -> SearchStrategy[Dict[str, Any]]:
        """
        Generate realistic configuration data for testing.
        
        Returns:
            Strategy generating configuration dictionaries.
        """
        return st.fixed_dictionaries({
            "base_url": st.one_of(
                st.just("https://open.bigmodel.cn/api/paas/v4"),
                st.just("http://localhost:8000/v1"),
                st.text(min_size=10, max_size=100).filter(lambda x: x.startswith("http"))
            ),
            "api_key": st.text(min_size=10, max_size=100, alphabet=string.ascii_letters + string.digits),
            "model_name": st.sampled_from(["autoglm-phone", "glm-4-flash", "gpt-3.5-turbo"]),
            "max_steps": st.integers(min_value=1, max_value=200),
            "device_id": st.one_of(
                st.none(),
                st.text(min_size=5, max_size=50, alphabet=string.ascii_letters + string.digits + "-_")
            ),
            "lang": st.sampled_from(["cn", "en"]),
            "verbose": st.booleans(),
            "enable_voice_input": st.booleans(),
            "asr_provider": PropertyTestGenerator.asr_providers(),
            "enable_safety": st.booleans()
        })
    
    @staticmethod
    def safety_scenarios() -> SearchStrategy[Dict[str, Any]]:
        """
        Generate safety-related test scenarios.
        
        Returns:
            Strategy generating safety scenario dictionaries.
        """
        high_risk_keywords = [
            "转账", "汇款", "付款", "充值", "验证码", "密码", 
            "银行卡", "身份证", "中奖", "投资", "理财"
        ]
        
        fraud_patterns = [
            "警察说我账户有问题",
            "快递包裹需要验证",
            "中奖了需要交手续费", 
            "医保卡被冻结",
            "银行卡异常需要验证"
        ]
        
        return st.fixed_dictionaries({
            "command": st.one_of(
                st.sampled_from(fraud_patterns),
                st.text(min_size=5, max_size=100).filter(
                    lambda x: any(keyword in x for keyword in high_risk_keywords)
                )
            ),
            "risk_level": st.sampled_from(["low", "medium", "high", "critical"]),
            "should_block": st.booleans(),
            "confirmation_required": st.booleans(),
            "fraud_indicators": st.lists(
                st.sampled_from(high_risk_keywords),
                min_size=0,
                max_size=3,
                unique=True
            )
        })
    
    @staticmethod
    def error_scenarios() -> SearchStrategy[Dict[str, Any]]:
        """
        Generate error scenarios for robustness testing.
        
        Returns:
            Strategy generating error scenario dictionaries.
        """
        error_types = [
            "network_timeout", "connection_refused", "device_disconnected",
            "asr_failure", "model_api_error", "invalid_config", 
            "permission_denied", "resource_exhausted"
        ]
        
        return st.fixed_dictionaries({
            "error_type": st.sampled_from(error_types),
            "error_message": st.text(min_size=10, max_size=200),
            "should_retry": st.booleans(),
            "max_retries": st.integers(min_value=0, max_value=5),
            "recovery_action": st.sampled_from([
                "restart_component", "fallback_provider", "user_notification", 
                "graceful_degradation", "abort_operation"
            ]),
            "timeout_seconds": st.floats(min_value=1.0, max_value=60.0)
        })
    
    @staticmethod
    def performance_constraints() -> SearchStrategy[Dict[str, float]]:
        """
        Generate performance constraint data for testing.
        
        Returns:
            Strategy generating performance constraint dictionaries.
        """
        return st.fixed_dictionaries({
            "max_response_time_ms": st.floats(min_value=100.0, max_value=5000.0),
            "max_memory_usage_mb": st.floats(min_value=50.0, max_value=1000.0),
            "max_cpu_usage_percent": st.floats(min_value=10.0, max_value=90.0),
            "min_accuracy_percent": st.floats(min_value=70.0, max_value=99.0),
            "max_error_rate_percent": st.floats(min_value=0.1, max_value=10.0)
        })


# Convenience functions for common generators
def generate_test_voice_commands(count: int = 10) -> List[str]:
    """Generate a list of test voice commands."""
    generator = PropertyTestGenerator.voice_commands()
    return [generator.example() for _ in range(count)]


def generate_test_device_interactions(count: int = 10) -> List[DeviceInteraction]:
    """Generate a list of test device interactions."""
    generator = PropertyTestGenerator.device_interactions()
    return [generator.example() for _ in range(count)]


def generate_test_configurations(count: int = 5) -> List[Dict[str, Any]]:
    """Generate a list of test configurations."""
    generator = PropertyTestGenerator.configuration_data()
    return [generator.example() for _ in range(count)]