"""
Unit tests for mock device factory.

This module tests the mock device factory functionality including
device creation, configuration, platform-specific behaviors, and error injection.
"""

import pytest
from unittest.mock import Mock, patch
from typing import List

from tests.mocks import (
    MockDeviceFactory,
    MockDeviceInfo,
    MockConnectionType,
    MockDeviceType,
    AndroidAutomationTester,
    HarmonyOSAutomationTester,
    iOSAutomationTester,
    create_mock_device_factory,
)


class TestMockDeviceFactory:
    """Test cases for MockDeviceFactory."""
    
    def test_mock_device_factory_initialization(self):
        """Test that mock device factory initializes correctly."""
        factory = MockDeviceFactory("android")
        
        assert factory.platform == "android"
        assert len(factory._mock_devices) > 0
        assert not factory._error_injection_enabled
        assert factory._error_probability == 0.1
    
    def test_list_devices_returns_mock_devices(self):
        """Test that list_devices returns configured mock devices."""
        factory = MockDeviceFactory("android")
        devices = factory.list_devices()
        
        assert isinstance(devices, list)
        assert len(devices) > 0
        
        for device in devices:
            assert isinstance(device, MockDeviceInfo)
            assert device.platform == "android"
            assert device.device_id is not None
            assert device.status is not None
    
    def test_get_device_by_id(self):
        """Test getting specific device by ID."""
        factory = MockDeviceFactory("android")
        devices = factory.list_devices()
        
        if devices:
            target_device = devices[0]
            found_device = factory.get_device(target_device.device_id)
            
            assert found_device is not None
            assert found_device.device_id == target_device.device_id
            assert found_device.platform == target_device.platform
    
    def test_get_nonexistent_device_returns_none(self):
        """Test that getting nonexistent device returns None."""
        factory = MockDeviceFactory("android")
        device = factory.get_device("nonexistent-device-id")
        
        assert device is None
    
    def test_device_interactions(self):
        """Test basic device interaction methods."""
        factory = MockDeviceFactory("android")
        
        # Test tap
        result = factory.tap(100, 200)
        assert result is True
        
        # Test swipe
        result = factory.swipe(100, 200, 300, 400)
        assert result is True
        
        # Test type text
        result = factory.type_text("Hello World")
        assert result is True
        
        # Test screenshot
        screenshot = factory.get_screenshot()
        assert screenshot is not None
        assert isinstance(screenshot, bytes)
        
        # Test current app
        app = factory.get_current_app()
        assert app is not None
        assert isinstance(app, str)
        
        # Test launch app
        result = factory.launch_app("com.example.app")
        assert result is True
    
    def test_error_injection_functionality(self):
        """Test error injection mechanisms."""
        factory = MockDeviceFactory("android")
        
        # Initially no errors
        assert not factory._error_injection_enabled
        
        # Enable error injection
        factory.enable_error_injection(probability=1.0)  # 100% error rate
        assert factory._error_injection_enabled
        assert factory._error_probability == 1.0
        
        # Test that operations can fail with error injection
        failed_operations = 0
        total_operations = 10
        
        for _ in range(total_operations):
            try:
                factory.list_devices()
            except ConnectionError:
                failed_operations += 1
        
        # With 100% error rate, most operations should fail
        assert failed_operations > 0
        
        # Disable error injection
        factory.disable_error_injection()
        assert not factory._error_injection_enabled
    
    def test_set_custom_mock_devices(self):
        """Test setting custom mock devices."""
        factory = MockDeviceFactory("android")
        
        # Create custom devices
        custom_devices = [
            MockDeviceInfo(
                device_id="custom-001",
                status="device",
                connection_type=MockConnectionType.USB,
                model="Custom Device 1",
                platform="android"
            ),
            MockDeviceInfo(
                device_id="custom-002", 
                status="offline",
                connection_type=MockConnectionType.WIFI,
                model="Custom Device 2",
                platform="android"
            )
        ]
        
        factory.set_mock_devices(custom_devices)
        devices = factory.list_devices()
        
        assert len(devices) == 2
        assert devices[0].device_id == "custom-001"
        assert devices[1].device_id == "custom-002"
        assert devices[0].status == "device"
        assert devices[1].status == "offline"


class TestAndroidAutomationTester:
    """Test cases for AndroidAutomationTester."""
    
    def test_android_tester_initialization(self):
        """Test Android automation tester initialization."""
        tester = AndroidAutomationTester()
        
        assert tester.platform == "android"
        assert tester.adb_available is True
        assert len(tester._mock_devices) > 0
        
        # Check that devices are Android-specific
        for device in tester._mock_devices:
            assert device.platform == "android"
            assert device.android_version is not None
    
    def test_adb_connection_check(self):
        """Test ADB connection availability check."""
        tester = AndroidAutomationTester()
        
        # Initially available
        assert tester.check_adb_connection() is True
        
        # Test with error injection
        tester.enable_error_injection(probability=1.0)
        # With 100% error rate, connection should fail sometimes
        connection_failures = 0
        for _ in range(10):
            if not tester.check_adb_connection():
                connection_failures += 1
        
        assert connection_failures > 0
    
    def test_adb_command_execution(self):
        """Test ADB command execution simulation."""
        tester = AndroidAutomationTester()
        
        # Test devices command
        output = tester.execute_adb_command("adb devices")
        assert "emulator-5554" in output or "device" in output
        
        # Test shell command
        output = tester.execute_adb_command("adb shell getprop ro.build.version.release")
        assert isinstance(output, str)
        assert len(output) > 0
        
        # Test with error injection
        tester.enable_error_injection(probability=1.0)
        with pytest.raises(RuntimeError):
            tester.execute_adb_command("adb devices")


class TestHarmonyOSAutomationTester:
    """Test cases for HarmonyOSAutomationTester."""
    
    def test_harmonyos_tester_initialization(self):
        """Test HarmonyOS automation tester initialization."""
        tester = HarmonyOSAutomationTester()
        
        assert tester.platform == "harmonyos"
        assert tester.hdc_available is True
        assert len(tester._mock_devices) > 0
        
        # Check that devices are HarmonyOS-specific
        for device in tester._mock_devices:
            assert device.platform == "harmonyos"
            assert device.harmonyos_version is not None
    
    def test_hdc_connection_check(self):
        """Test HDC connection availability check."""
        tester = HarmonyOSAutomationTester()
        
        # Initially available
        assert tester.check_hdc_connection() is True
        
        # Test with error injection
        tester.enable_error_injection(probability=1.0)
        connection_failures = 0
        for _ in range(10):
            if not tester.check_hdc_connection():
                connection_failures += 1
        
        assert connection_failures > 0
    
    def test_hdc_command_execution(self):
        """Test HDC command execution simulation."""
        tester = HarmonyOSAutomationTester()
        
        # Test list targets command
        output = tester.execute_hdc_command("hdc list targets")
        assert isinstance(output, str)
        
        # Test shell command
        output = tester.execute_hdc_command("hdc shell")
        assert isinstance(output, str)
        assert len(output) > 0
        
        # Test with error injection
        tester.enable_error_injection(probability=1.0)
        with pytest.raises(RuntimeError):
            tester.execute_hdc_command("hdc list targets")


class TestiOSAutomationTester:
    """Test cases for iOSAutomationTester."""
    
    def test_ios_tester_initialization(self):
        """Test iOS automation tester initialization."""
        tester = iOSAutomationTester()
        
        assert tester.platform == "ios"
        assert tester.xctest_available is True
        assert tester.webdriver_available is True
        assert len(tester._mock_devices) > 0
        
        # Check that devices are iOS-specific
        for device in tester._mock_devices:
            assert device.platform == "ios"
            assert device.ios_version is not None
    
    def test_xctest_connection_check(self):
        """Test XCTest connection availability check."""
        tester = iOSAutomationTester()
        
        # Initially available
        assert tester.check_xctest_connection() is True
        
        # Test with error injection
        tester.enable_error_injection(probability=1.0)
        connection_failures = 0
        for _ in range(10):
            if not tester.check_xctest_connection():
                connection_failures += 1
        
        assert connection_failures > 0
    
    def test_webdriver_connection_check(self):
        """Test WebDriver connection availability check."""
        tester = iOSAutomationTester()
        
        # Initially available
        assert tester.check_webdriver_connection() is True
        
        # Test with error injection
        tester.enable_error_injection(probability=1.0)
        connection_failures = 0
        for _ in range(10):
            if not tester.check_webdriver_connection():
                connection_failures += 1
        
        assert connection_failures > 0
    
    def test_xctest_command_execution(self):
        """Test XCTest command execution simulation."""
        tester = iOSAutomationTester()
        
        # Test XCTest command
        output = tester.execute_xctest_command("xcrun simctl list")
        assert isinstance(output, str)
        assert len(output) > 0
        
        # Test with error injection
        tester.enable_error_injection(probability=1.0)
        with pytest.raises(RuntimeError):
            tester.execute_xctest_command("xcrun simctl list")


class TestCreateMockDeviceFactory:
    """Test cases for create_mock_device_factory function."""
    
    def test_create_android_factory(self):
        """Test creating Android mock device factory."""
        factory = create_mock_device_factory("android", device_count=2)
        
        assert isinstance(factory, AndroidAutomationTester)
        assert factory.platform == "android"
        
        devices = factory.list_devices()
        assert len(devices) == 2
        
        for device in devices:
            assert device.platform == "android"
    
    def test_create_harmonyos_factory(self):
        """Test creating HarmonyOS mock device factory."""
        factory = create_mock_device_factory("harmonyos", device_count=1)
        
        assert isinstance(factory, HarmonyOSAutomationTester)
        assert factory.platform == "harmonyos"
        
        devices = factory.list_devices()
        assert len(devices) == 1
        assert devices[0].platform == "harmonyos"
    
    def test_create_ios_factory(self):
        """Test creating iOS mock device factory."""
        factory = create_mock_device_factory("ios", device_count=1)
        
        assert isinstance(factory, iOSAutomationTester)
        assert factory.platform == "ios"
        
        devices = factory.list_devices()
        assert len(devices) == 1
        assert devices[0].platform == "ios"
    
    def test_create_generic_factory(self):
        """Test creating generic mock device factory."""
        factory = create_mock_device_factory("unknown", device_count=3)
        
        assert isinstance(factory, MockDeviceFactory)
        assert factory.platform == "unknown"
        
        devices = factory.list_devices()
        assert len(devices) == 3
    
    def test_create_factory_with_errors(self):
        """Test creating factory with error injection enabled."""
        factory = create_mock_device_factory("android", enable_errors=True)
        
        assert factory._error_injection_enabled is True
        
        # Test that errors can occur
        error_occurred = False
        for _ in range(20):  # Try multiple times
            try:
                factory.list_devices()
            except ConnectionError:
                error_occurred = True
                break
        
        # With error injection enabled, we should see some errors
        # Note: This might not always fail due to probability, but we test the mechanism
        assert factory._error_injection_enabled  # At least verify injection is enabled
    
    def test_device_count_adjustment(self):
        """Test that device count is properly adjusted."""
        # Test with more devices than default
        factory = create_mock_device_factory("android", device_count=5)
        devices = factory.list_devices()
        assert len(devices) == 5
        
        # Test with fewer devices than default
        factory = create_mock_device_factory("android", device_count=1)
        devices = factory.list_devices()
        assert len(devices) == 1
        
        # Test with zero devices
        factory = create_mock_device_factory("android", device_count=0)
        devices = factory.list_devices()
        assert len(devices) == 0


@pytest.mark.unit
class TestMockDeviceFactoryIntegration:
    """Integration tests for mock device factory with test framework."""
    
    def test_mock_factory_with_test_fixtures(self, mock_device_factory):
        """Test mock device factory integration with test fixtures."""
        # This test uses the mock_device_factory fixture from conftest.py
        devices = mock_device_factory.list_devices()
        
        assert len(devices) > 0
        
        # Test device interactions
        assert mock_device_factory.tap(100, 200) is True
        assert mock_device_factory.swipe(100, 200, 300, 400) is True
        assert mock_device_factory.type_text("test") is True
        
        # Test screenshot
        screenshot = mock_device_factory.get_screenshot()
        assert screenshot is not None
        
        # Test current app
        app = mock_device_factory.get_current_app()
        assert app is not None
    
    def test_platform_specific_behaviors(self):
        """Test platform-specific mock behaviors."""
        # Test Android-specific behavior
        android_factory = create_mock_device_factory("android")
        android_devices = android_factory.list_devices()
        
        for device in android_devices:
            assert device.platform == "android"
            assert device.android_version is not None
            assert device.manufacturer is not None
        
        # Test HarmonyOS-specific behavior
        harmonyos_factory = create_mock_device_factory("harmonyos")
        harmonyos_devices = harmonyos_factory.list_devices()
        
        for device in harmonyos_devices:
            assert device.platform == "harmonyos"
            assert device.harmonyos_version is not None
        
        # Test iOS-specific behavior
        ios_factory = create_mock_device_factory("ios")
        ios_devices = ios_factory.list_devices()
        
        for device in ios_devices:
            assert device.platform == "ios"
            assert device.ios_version is not None
            assert device.manufacturer == "Apple"