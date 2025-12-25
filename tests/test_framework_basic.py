"""
Basic tests for the testing framework itself.

This module contains tests to validate that the testing framework
is properly set up and functioning correctly.
"""

import pytest
import tempfile
import os
from hypothesis import given, strategies as st

from tests.framework.manager import TestFrameworkManager, TestConfig, TestResult
from tests.framework.generators import PropertyTestGenerator


class TestFrameworkBasic:
    """Basic tests for the testing framework components."""
    
    def test_test_config_creation(self):
        """Test that TestConfig can be created with default values."""
        config = TestConfig()
        
        assert config.max_test_iterations == 100
        assert config.timeout_seconds == 30
        assert config.test_android is True
        assert config.test_harmonyos is True
        assert config.test_ios is True
        assert config.use_mock_devices is True
    
    def test_test_config_customization(self):
        """Test that TestConfig can be customized."""
        config = TestConfig(
            max_test_iterations=200,
            timeout_seconds=60,
            test_android=False,
            use_mock_devices=False
        )
        
        assert config.max_test_iterations == 200
        assert config.timeout_seconds == 60
        assert config.test_android is False
        assert config.use_mock_devices is False
    
    def test_test_result_creation(self):
        """Test that TestResult can be created and contains expected fields."""
        result = TestResult(
            test_name="test_example",
            test_type="unit",
            success=True,
            execution_time_ms=150.5,
            iterations_run=1
        )
        
        assert result.test_name == "test_example"
        assert result.test_type == "unit"
        assert result.success is True
        assert result.execution_time_ms == 150.5
        assert result.iterations_run == 1
        assert result.counterexample is None
        assert result.error_message is None
    
    def test_framework_manager_initialization(self):
        """Test that TestFrameworkManager can be initialized."""
        config = TestConfig(use_mock_devices=True)
        manager = TestFrameworkManager(config)
        
        assert manager.config == config
        assert manager.test_results == []
        assert manager.temp_dir is None
        assert manager.start_time is None
    
    def test_framework_manager_environment_setup(self):
        """Test that test environment can be set up and torn down."""
        manager = TestFrameworkManager()
        
        # Setup environment
        manager.setup_test_environment()
        
        assert manager.temp_dir is not None
        assert os.path.exists(manager.temp_dir)
        assert os.environ.get("SILVERGUARD_TEST_MODE") == "true"
        assert manager.start_time is not None
        
        # Teardown environment
        temp_dir = manager.temp_dir
        manager.teardown_test_environment()
        
        assert not os.path.exists(temp_dir)
        assert "SILVERGUARD_TEST_MODE" not in os.environ
    
    def test_add_test_result(self):
        """Test that test results can be added to the manager."""
        manager = TestFrameworkManager()
        
        result1 = TestResult("test1", "unit", True, 100.0)
        result2 = TestResult("test2", "property", False, 200.0)
        
        manager.add_test_result(result1)
        manager.add_test_result(result2)
        
        assert len(manager.test_results) == 2
        assert manager.test_results[0] == result1
        assert manager.test_results[1] == result2


class TestPropertyGenerators:
    """Tests for property test generators."""
    
    @given(PropertyTestGenerator.platforms())
    def test_platform_generator(self, platform):
        """Test that platform generator produces valid platforms."""
        assert platform in ["android", "harmonyos", "ios"]
    
    @given(PropertyTestGenerator.coordinates())
    def test_coordinates_generator(self, coordinates):
        """Test that coordinates generator produces valid coordinates."""
        x, y = coordinates
        assert isinstance(x, int)
        assert isinstance(y, int)
        assert 0 <= x <= 1920
        assert 0 <= y <= 1080
    
    @given(PropertyTestGenerator.device_actions())
    def test_device_actions_generator(self, action):
        """Test that device actions generator produces valid actions."""
        valid_actions = [
            "tap", "double_tap", "long_press", "swipe", 
            "type_text", "clear_text", "screenshot", 
            "back", "home", "launch_app"
        ]
        assert action in valid_actions
    
    @given(PropertyTestGenerator.device_interactions())
    def test_device_interactions_generator(self, interaction):
        """Test that device interactions generator produces valid interactions."""
        assert interaction.platform in ["android", "harmonyos", "ios"]
        assert isinstance(interaction.action_type, str)
        assert isinstance(interaction.execution_time_ms, float)
        assert isinstance(interaction.success, bool)
        
        if interaction.coordinates is not None:
            x, y = interaction.coordinates
            assert isinstance(x, int) and isinstance(y, int)
        
        if interaction.text_input is not None:
            assert isinstance(interaction.text_input, str)
    
    @given(PropertyTestGenerator.voice_commands())
    def test_voice_commands_generator(self, command):
        """Test that voice commands generator produces valid commands."""
        assert isinstance(command, str)
        assert len(command) > 0
        # Should contain Chinese characters for realistic voice commands
        assert any('\u4e00' <= char <= '\u9fff' for char in command)
    
    @given(PropertyTestGenerator.asr_providers())
    def test_asr_providers_generator(self, provider):
        """Test that ASR providers generator produces valid providers."""
        valid_providers = ["aliyun", "baidu", "openai", "tingwu", "xunfei"]
        assert provider in valid_providers
    
    @given(PropertyTestGenerator.configuration_data())
    def test_configuration_data_generator(self, config_data):
        """Test that configuration data generator produces valid configurations."""
        required_keys = [
            "base_url", "api_key", "model_name", "max_steps", 
            "device_id", "lang", "verbose", "enable_voice_input", 
            "asr_provider", "enable_safety"
        ]
        
        for key in required_keys:
            assert key in config_data
        
        assert isinstance(config_data["max_steps"], int)
        assert config_data["max_steps"] >= 1
        assert config_data["lang"] in ["cn", "en"]
        assert isinstance(config_data["verbose"], bool)
        assert isinstance(config_data["enable_voice_input"], bool)
    
    @given(PropertyTestGenerator.safety_scenarios())
    def test_safety_scenarios_generator(self, scenario):
        """Test that safety scenarios generator produces valid scenarios."""
        required_keys = [
            "command", "risk_level", "should_block", 
            "confirmation_required", "fraud_indicators"
        ]
        
        for key in required_keys:
            assert key in scenario
        
        assert scenario["risk_level"] in ["low", "medium", "high", "critical"]
        assert isinstance(scenario["should_block"], bool)
        assert isinstance(scenario["confirmation_required"], bool)
        assert isinstance(scenario["fraud_indicators"], list)
    
    @given(PropertyTestGenerator.error_scenarios())
    def test_error_scenarios_generator(self, scenario):
        """Test that error scenarios generator produces valid scenarios."""
        required_keys = [
            "error_type", "error_message", "should_retry", 
            "max_retries", "recovery_action", "timeout_seconds"
        ]
        
        for key in required_keys:
            assert key in scenario
        
        assert isinstance(scenario["max_retries"], int)
        assert scenario["max_retries"] >= 0
        assert isinstance(scenario["timeout_seconds"], float)
        assert scenario["timeout_seconds"] > 0


class TestFrameworkIntegration:
    """Integration tests for framework components working together."""
    
    def test_framework_with_mock_fixtures(self, mock_device_factory, mock_asr_engine):
        """Test that framework works with mock fixtures."""
        # Test that mock fixtures are properly configured
        assert mock_device_factory is not None
        assert mock_asr_engine is not None
        
        # Test mock device factory functionality
        screenshot = mock_device_factory.get_screenshot()
        assert screenshot.base64_data == "mock_screenshot_data"
        assert screenshot.width == 1080
        assert screenshot.height == 1920
        
        current_app = mock_device_factory.get_current_app()
        assert current_app == "com.example.testapp"
        
        # Test mock ASR engine functionality
        transcription = mock_asr_engine.transcribe(b"mock_audio_data")
        assert transcription == "测试语音命令"
        assert mock_asr_engine.is_available() is True
    
    def test_framework_with_sample_data(self, sample_voice_commands, sample_safety_scenarios):
        """Test that framework works with sample test data."""
        # Test sample voice commands
        assert len(sample_voice_commands) == 10
        for command in sample_voice_commands:
            assert isinstance(command, str)
            assert len(command) > 0
        
        # Test sample safety scenarios
        assert len(sample_safety_scenarios) == 4
        for scenario in sample_safety_scenarios:
            assert "command" in scenario
            assert "risk_level" in scenario
            assert "should_block" in scenario
            assert "fraud_indicators" in scenario
    
    def test_end_to_end_framework_usage(self, temp_dir):
        """Test end-to-end usage of the testing framework."""
        # Create test configuration
        config = TestConfig(
            max_test_iterations=10,  # Reduced for faster testing
            timeout_seconds=10,
            use_mock_devices=True,
            generate_coverage_report=False
        )
        
        # Create framework manager
        manager = TestFrameworkManager(config)
        
        try:
            # Setup environment
            manager.setup_test_environment()
            
            # Add some test results
            result1 = TestResult("test_basic", "unit", True, 50.0, iterations_run=1)
            result2 = TestResult("test_property", "property", True, 150.0, iterations_run=10)
            
            manager.add_test_result(result1)
            manager.add_test_result(result2)
            
            # Generate report
            report_file = os.path.join(temp_dir, "test_report.html")
            manager.generate_report(report_file)
            
            # Verify report was created
            assert os.path.exists(report_file)
            
            # Verify report content
            with open(report_file, 'r', encoding='utf-8') as f:
                content = f.read()
                assert "SilverGuard Comprehensive Test Report" in content
                assert "test_basic" in content
                assert "test_property" in content
                assert "<strong>Total Tests:</strong> 2" in content
        
        finally:
            # Always cleanup
            manager.teardown_test_environment()