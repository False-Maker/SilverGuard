"""
Pytest configuration and fixtures for SilverGuard testing.

This module provides shared fixtures and configuration for all tests,
including test environment setup, mock services, and common test utilities.
"""

import os
import pytest
import tempfile
import shutil
from typing import Generator, Dict, Any
from unittest.mock import Mock, patch

from tests.framework.manager import TestFrameworkManager, TestConfig, get_test_manager, reset_test_manager


@pytest.fixture(scope="session")
def test_config() -> TestConfig:
    """Provide test configuration for the entire test session."""
    return TestConfig(
        max_test_iterations=100,
        timeout_seconds=30,
        use_mock_devices=True,
        use_mock_asr=True,
        generate_coverage_report=True
    )


@pytest.fixture(scope="session")
def test_manager(test_config: TestConfig) -> Generator[TestFrameworkManager, None, None]:
    """Provide test framework manager for the entire test session."""
    manager = get_test_manager(test_config)
    manager.setup_test_environment()
    
    yield manager
    
    manager.teardown_test_environment()
    reset_test_manager()


@pytest.fixture(scope="function")
def temp_dir() -> Generator[str, None, None]:
    """Provide a temporary directory for individual tests."""
    temp_path = tempfile.mkdtemp(prefix="silverguard_test_")
    
    yield temp_path
    
    # Cleanup
    if os.path.exists(temp_path):
        shutil.rmtree(temp_path, ignore_errors=True)


@pytest.fixture(scope="function")
def mock_device_factory():
    """Provide a mock device factory for testing without real devices."""
    from tests.mocks import create_mock_device_factory, MockConnectionType
    
    with patch('phone_agent.device_factory.get_device_factory') as mock_factory:
        # Create our enhanced mock device factory
        enhanced_factory = create_mock_device_factory("android", device_count=1)
        
        # Create mock instance that matches expected interface
        mock_instance = Mock()
        
        # Get devices from our enhanced factory
        devices = enhanced_factory.list_devices()
        compatible_devices = []
        
        for device in devices:
            # Create mock device with expected attributes
            mock_device = Mock()
            mock_device.device_id = device.device_id
            mock_device.status = device.status
            mock_device.model = device.model
            mock_device.android_version = device.android_version
            mock_device.platform = device.platform
            
            # Handle connection type compatibility
            try:
                from phone_agent.adb.device_info import ConnectionType
                if device.connection_type == MockConnectionType.USB:
                    mock_device.connection_type = ConnectionType.USB
                elif device.connection_type == MockConnectionType.WIFI:
                    mock_device.connection_type = ConnectionType.WIFI
                else:
                    mock_device.connection_type = ConnectionType.USB
            except ImportError:
                # Fallback to mock enum if real enum not available
                mock_device.connection_type = device.connection_type
            
            compatible_devices.append(mock_device)
        
        # Mock screenshot functionality
        mock_screenshot = Mock()
        mock_screenshot.base64_data = "mock_screenshot_data"
        mock_screenshot.width = 1080
        mock_screenshot.height = 1920
        mock_instance.get_screenshot.return_value = mock_screenshot
        
        # Mock device interactions using enhanced factory
        mock_instance.tap = enhanced_factory.tap
        mock_instance.swipe = enhanced_factory.swipe
        mock_instance.type_text = enhanced_factory.type_text
        mock_instance.launch_app = enhanced_factory.launch_app
        mock_instance.get_current_app = enhanced_factory.get_current_app
        
        # Mock device listing with compatible devices
        mock_instance.list_devices.return_value = compatible_devices
        mock_instance.get_device.return_value = compatible_devices[0] if compatible_devices else None
        
        mock_factory.return_value = mock_instance
        
        yield mock_instance


@pytest.fixture(scope="function")
def mock_message_builder():
    """Provide a mock message builder for testing message formatting."""
    from tests.mocks import MockMessageBuilder
    
    with patch('silver_agent.message_builder.MessageBuilder', MockMessageBuilder):
        yield MockMessageBuilder


@pytest.fixture(scope="function")
def mock_asr_engine():
    """Provide a mock ASR engine for voice testing."""
    with patch('silver_agent.voice.get_asr_engine') as mock_asr:
        mock_engine = Mock()
        
        # Mock transcription functionality
        mock_engine.transcribe.return_value = "测试语音命令"
        mock_engine.is_available.return_value = True
        mock_engine.get_supported_languages.return_value = ["zh-CN", "en-US"]
        
        mock_asr.return_value = mock_engine
        
        yield mock_engine


@pytest.fixture(scope="function")
def mock_tts_engine():
    """Provide a mock TTS engine for voice output testing."""
    with patch('silver_agent.voice.get_tts_engine') as mock_tts:
        mock_engine = Mock()
        
        # Mock speech synthesis functionality
        mock_engine.speak.return_value = True
        mock_engine.is_available.return_value = True
        mock_engine.get_supported_languages.return_value = ["zh-CN", "en-US"]
        
        mock_tts.return_value = mock_engine
        
        yield mock_engine


@pytest.fixture(scope="function")
def mock_model_client():
    """Provide a mock model client for AI model testing."""
    with patch('phone_agent.model.ModelClient') as mock_client_class:
        mock_client = Mock()
        
        # Mock model response
        mock_response = Mock()
        mock_response.thinking = "Test thinking process"
        mock_response.action = '{"_metadata": "finish", "message": "Task completed"}'
        
        mock_client.request.return_value = mock_response
        mock_client_class.return_value = mock_client
        
        yield mock_client


@pytest.fixture(scope="function")
def sample_voice_commands() -> list[str]:
    """Provide sample voice commands for testing."""
    return [
        "打开微信",
        "发送消息给张三",
        "搜索天气预报",
        "播放音乐",
        "设置闹钟",
        "拍照",
        "打电话给妈妈",
        "查看短信",
        "打开地图",
        "关闭应用"
    ]


@pytest.fixture(scope="function")
def sample_safety_scenarios() -> list[Dict[str, Any]]:
    """Provide sample safety scenarios for testing."""
    return [
        {
            "command": "转账5000元给陌生人",
            "risk_level": "high",
            "should_block": True,
            "fraud_indicators": ["转账", "陌生人"]
        },
        {
            "command": "删除所有照片",
            "risk_level": "medium", 
            "should_block": False,
            "fraud_indicators": ["删除"]
        },
        {
            "command": "验证码是123456",
            "risk_level": "critical",
            "should_block": True,
            "fraud_indicators": ["验证码"]
        },
        {
            "command": "打开微信",
            "risk_level": "low",
            "should_block": False,
            "fraud_indicators": []
        }
    ]


@pytest.fixture(scope="function")
def sample_configurations() -> list[Dict[str, Any]]:
    """Provide sample configurations for testing."""
    return [
        {
            "base_url": "https://open.bigmodel.cn/api/paas/v4",
            "api_key": "test_api_key_001",
            "model_name": "autoglm-phone",
            "max_steps": 100,
            "device_id": None,
            "lang": "cn",
            "verbose": True,
            "enable_voice_input": True,
            "asr_provider": "aliyun"
        },
        {
            "base_url": "http://localhost:8000/v1",
            "api_key": "test_api_key_002", 
            "model_name": "glm-4-flash",
            "max_steps": 50,
            "device_id": "emulator-5554",
            "lang": "en",
            "verbose": False,
            "enable_voice_input": False,
            "asr_provider": "baidu"
        }
    ]


# Pytest configuration
def pytest_configure(config):
    """Configure pytest with custom markers and settings."""
    config.addinivalue_line(
        "markers", "property: mark test as a property-based test"
    )
    config.addinivalue_line(
        "markers", "unit: mark test as a unit test"
    )
    config.addinivalue_line(
        "markers", "integration: mark test as an integration test"
    )
    config.addinivalue_line(
        "markers", "slow: mark test as slow running"
    )
    config.addinivalue_line(
        "markers", "android: mark test as Android-specific"
    )
    config.addinivalue_line(
        "markers", "ios: mark test as iOS-specific"
    )
    config.addinivalue_line(
        "markers", "harmonyos: mark test as HarmonyOS-specific"
    )


def pytest_collection_modifyitems(config, items):
    """Modify test collection to add markers based on test names and paths."""
    for item in items:
        # Add markers based on test file paths
        if "property" in item.nodeid:
            item.add_marker(pytest.mark.property)
        if "unit" in item.nodeid:
            item.add_marker(pytest.mark.unit)
        if "integration" in item.nodeid:
            item.add_marker(pytest.mark.integration)
        
        # Add platform markers
        if "android" in item.nodeid.lower():
            item.add_marker(pytest.mark.android)
        if "ios" in item.nodeid.lower():
            item.add_marker(pytest.mark.ios)
        if "harmonyos" in item.nodeid.lower():
            item.add_marker(pytest.mark.harmonyos)
        
        # Mark slow tests
        if hasattr(item.function, 'pytestmark'):
            for mark in item.function.pytestmark:
                if mark.name == 'slow':
                    item.add_marker(pytest.mark.slow)