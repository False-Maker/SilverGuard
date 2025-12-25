"""
Mock device factory for testing without physical devices.

This module provides mock implementations of device factories and platform-specific
automation testers that simulate real device behavior for comprehensive testing.
"""

import random
import time
from dataclasses import dataclass
from enum import Enum
from typing import Any, Dict, List, Optional, Tuple, Union
from unittest.mock import Mock, MagicMock


class MockConnectionType(Enum):
    """Mock connection types for testing."""
    USB = "usb"
    WIFI = "wifi"
    BLUETOOTH = "bluetooth"


class MockDeviceType(Enum):
    """Mock device types for testing."""
    ADB = "adb"
    HDC = "hdc"
    IOS = "ios"


@dataclass
class MockDeviceInfo:
    """Mock device information for testing."""
    device_id: str
    status: str
    connection_type: MockConnectionType
    model: str
    platform: str
    android_version: Optional[str] = None
    ios_version: Optional[str] = None
    harmonyos_version: Optional[str] = None
    manufacturer: Optional[str] = None
    screen_resolution: Optional[Tuple[int, int]] = None
    api_level: Optional[int] = None
    supports_touch: bool = True
    supports_keyboard: bool = True
    supports_screenshot: bool = True
    supports_app_launch: bool = True


class MockDeviceFactory:
    """
    Mock device factory for testing without physical devices.
    
    This factory creates mock devices that simulate real device behavior
    while providing predictable responses for testing.
    """
    
    def __init__(self, platform: str = "android"):
        """
        Initialize mock device factory.
        
        Args:
            platform: Target platform ("android", "harmonyos", "ios").
        """
        self.platform = platform
        self._mock_devices: List[MockDeviceInfo] = []
        self._error_injection_enabled = False
        self._error_probability = 0.1
        
        # Initialize with default mock devices
        self._initialize_mock_devices()
    
    def _initialize_mock_devices(self) -> None:
        """Initialize default mock devices for testing."""
        if self.platform == "android":
            self._mock_devices = [
                MockDeviceInfo(
                    device_id="emulator-5554",
                    status="device",
                    connection_type=MockConnectionType.USB,
                    model="sdk_gphone64_x86_64",
                    platform="android",
                    android_version="13",
                    manufacturer="Google",
                    screen_resolution=(1080, 1920),
                    api_level=33,
                ),
                MockDeviceInfo(
                    device_id="device-001",
                    status="device", 
                    connection_type=MockConnectionType.WIFI,
                    model="SM-G991B",
                    platform="android",
                    android_version="12",
                    manufacturer="Samsung",
                    screen_resolution=(1440, 3200),
                    api_level=31,
                )
            ]
        elif self.platform == "harmonyos":
            self._mock_devices = [
                MockDeviceInfo(
                    device_id="hdc-device-001",
                    status="Connected",
                    connection_type=MockConnectionType.USB,
                    model="Mate 50 Pro",
                    platform="harmonyos",
                    harmonyos_version="3.0",
                    manufacturer="Huawei",
                    screen_resolution=(1212, 2616),
                )
            ]
        elif self.platform == "ios":
            self._mock_devices = [
                MockDeviceInfo(
                    device_id="ios-simulator-001",
                    status="Booted",
                    connection_type=MockConnectionType.USB,
                    model="iPhone 14 Pro",
                    platform="ios",
                    ios_version="16.0",
                    manufacturer="Apple",
                    screen_resolution=(1179, 2556),
                )
            ]
    
    def set_mock_devices(self, devices: List[MockDeviceInfo]) -> None:
        """
        Set custom mock devices for testing.
        
        Args:
            devices: List of mock device info objects.
        """
        self._mock_devices = devices
    
    def enable_error_injection(self, probability: float = 0.1) -> None:
        """
        Enable error injection for robustness testing.
        
        Args:
            probability: Probability of injecting errors (0.0 to 1.0).
        """
        self._error_injection_enabled = True
        self._error_probability = probability
    
    def disable_error_injection(self) -> None:
        """Disable error injection."""
        self._error_injection_enabled = False
    
    def _should_inject_error(self) -> bool:
        """Check if an error should be injected."""
        return (self._error_injection_enabled and 
                random.random() < self._error_probability)
    
    def list_devices(self) -> List[MockDeviceInfo]:
        """
        List available mock devices.
        
        Returns:
            List of mock device info objects.
        """
        if self._should_inject_error():
            raise ConnectionError("Failed to enumerate devices")
        
        return self._mock_devices.copy()
    
    def get_device(self, device_id: str) -> Optional[MockDeviceInfo]:
        """
        Get specific mock device by ID.
        
        Args:
            device_id: Device identifier.
            
        Returns:
            Mock device info or None if not found.
        """
        if self._should_inject_error():
            raise ConnectionError(f"Failed to connect to device {device_id}")
        
        for device in self._mock_devices:
            if device.device_id == device_id:
                return device
        return None
    
    def tap(self, x: int, y: int, device_id: Optional[str] = None) -> bool:
        """
        Simulate tap action on mock device.
        
        Args:
            x: X coordinate.
            y: Y coordinate.
            device_id: Optional device identifier.
            
        Returns:
            True if successful, False otherwise.
        """
        if self._should_inject_error():
            return False
        
        # Simulate execution time
        time.sleep(0.01)
        return True
    
    def swipe(self, x1: int, y1: int, x2: int, y2: int, 
              duration: int = 500, device_id: Optional[str] = None) -> bool:
        """
        Simulate swipe action on mock device.
        
        Args:
            x1, y1: Start coordinates.
            x2, y2: End coordinates.
            duration: Swipe duration in milliseconds.
            device_id: Optional device identifier.
            
        Returns:
            True if successful, False otherwise.
        """
        if self._should_inject_error():
            return False
        
        # Simulate execution time based on duration
        time.sleep(duration / 1000.0)
        return True
    
    def type_text(self, text: str, device_id: Optional[str] = None) -> bool:
        """
        Simulate text input on mock device.
        
        Args:
            text: Text to type.
            device_id: Optional device identifier.
            
        Returns:
            True if successful, False otherwise.
        """
        if self._should_inject_error():
            return False
        
        # Simulate typing time
        time.sleep(len(text) * 0.01)
        return True
    
    def get_screenshot(self, device_id: Optional[str] = None) -> Optional[bytes]:
        """
        Simulate screenshot capture on mock device.
        
        Args:
            device_id: Optional device identifier.
            
        Returns:
            Mock screenshot data or None if failed.
        """
        if self._should_inject_error():
            return None
        
        # Return mock PNG data
        mock_png_header = b'\x89PNG\r\n\x1a\n'
        mock_data = mock_png_header + b'mock_screenshot_data' * 100
        return mock_data
    
    def get_current_app(self, device_id: Optional[str] = None) -> Optional[str]:
        """
        Simulate current app detection on mock device.
        
        Args:
            device_id: Optional device identifier.
            
        Returns:
            Mock current app package name or None if failed.
        """
        if self._should_inject_error():
            return None
        
        mock_apps = [
            "com.android.launcher3",
            "com.android.settings", 
            "com.tencent.mm",
            "com.alipay.mobile.quinox",
            "com.ss.android.ugc.aweme"
        ]
        return random.choice(mock_apps)
    
    def launch_app(self, package_name: str, device_id: Optional[str] = None) -> bool:
        """
        Simulate app launch on mock device.
        
        Args:
            package_name: App package name to launch.
            device_id: Optional device identifier.
            
        Returns:
            True if successful, False otherwise.
        """
        if self._should_inject_error():
            return False
        
        # Simulate app launch time
        time.sleep(0.5)
        return True


class AndroidAutomationTester(MockDeviceFactory):
    """Mock Android automation tester with ADB simulation."""
    
    def __init__(self):
        super().__init__("android")
        self.adb_available = True
    
    def check_adb_connection(self) -> bool:
        """Check if ADB connection is available."""
        return self.adb_available and not self._should_inject_error()
    
    def execute_adb_command(self, command: str, device_id: Optional[str] = None) -> str:
        """
        Simulate ADB command execution.
        
        Args:
            command: ADB command to execute.
            device_id: Optional device identifier.
            
        Returns:
            Mock command output.
        """
        if self._should_inject_error():
            raise RuntimeError(f"ADB command failed: {command}")
        
        # Mock common ADB command responses
        if "devices" in command:
            return "List of devices attached\nemulator-5554\tdevice\n"
        elif "shell getprop" in command:
            return "mock_property_value"
        elif "shell dumpsys" in command:
            return "mock_dumpsys_output"
        else:
            return "mock_adb_output"


class HarmonyOSAutomationTester(MockDeviceFactory):
    """Mock HarmonyOS automation tester with HDC simulation."""
    
    def __init__(self):
        super().__init__("harmonyos")
        self.hdc_available = True
    
    def check_hdc_connection(self) -> bool:
        """Check if HDC connection is available."""
        return self.hdc_available and not self._should_inject_error()
    
    def execute_hdc_command(self, command: str, device_id: Optional[str] = None) -> str:
        """
        Simulate HDC command execution.
        
        Args:
            command: HDC command to execute.
            device_id: Optional device identifier.
            
        Returns:
            Mock command output.
        """
        if self._should_inject_error():
            raise RuntimeError(f"HDC command failed: {command}")
        
        # Mock common HDC command responses
        if "list targets" in command:
            return "[Empty]"
        elif "shell" in command:
            return "mock_shell_output"
        else:
            return "mock_hdc_output"


class iOSAutomationTester(MockDeviceFactory):
    """Mock iOS automation tester with XCTest simulation."""
    
    def __init__(self):
        super().__init__("ios")
        self.xctest_available = True
        self.webdriver_available = True
    
    def check_xctest_connection(self) -> bool:
        """Check if XCTest connection is available."""
        return self.xctest_available and not self._should_inject_error()
    
    def check_webdriver_connection(self) -> bool:
        """Check if WebDriver connection is available."""
        return self.webdriver_available and not self._should_inject_error()
    
    def execute_xctest_command(self, command: str, device_id: Optional[str] = None) -> str:
        """
        Simulate XCTest command execution.
        
        Args:
            command: XCTest command to execute.
            device_id: Optional device identifier.
            
        Returns:
            Mock command output.
        """
        if self._should_inject_error():
            raise RuntimeError(f"XCTest command failed: {command}")
        
        return "mock_xctest_output"


def create_mock_device_factory(platform: str, 
                             device_count: int = 1,
                             enable_errors: bool = False) -> MockDeviceFactory:
    """
    Create a mock device factory for testing.
    
    Args:
        platform: Target platform ("android", "harmonyos", "ios").
        device_count: Number of mock devices to create.
        enable_errors: Whether to enable error injection.
        
    Returns:
        Mock device factory instance.
    """
    if platform == "android":
        factory = AndroidAutomationTester()
    elif platform == "harmonyos":
        factory = HarmonyOSAutomationTester()
    elif platform == "ios":
        factory = iOSAutomationTester()
    else:
        factory = MockDeviceFactory(platform)
    
    # Adjust device count
    if device_count != len(factory._mock_devices):
        # Create additional devices or trim existing ones
        base_devices = factory._mock_devices.copy()
        factory._mock_devices = []
        
        for i in range(device_count):
            if i < len(base_devices):
                factory._mock_devices.append(base_devices[i])
            else:
                # Create additional mock device
                base_device = base_devices[0] if base_devices else MockDeviceInfo(
                    device_id=f"mock-device-{i}",
                    status="device",
                    connection_type=MockConnectionType.USB,
                    model="Mock Device",
                    platform=platform
                )
                new_device = MockDeviceInfo(
                    device_id=f"{base_device.device_id}-{i}",
                    status=base_device.status,
                    connection_type=base_device.connection_type,
                    model=base_device.model,
                    platform=platform,
                    android_version=base_device.android_version,
                    ios_version=base_device.ios_version,
                    harmonyos_version=base_device.harmonyos_version,
                    manufacturer=base_device.manufacturer,
                    screen_resolution=base_device.screen_resolution,
                    api_level=base_device.api_level,
                )
                factory._mock_devices.append(new_device)
    
    if enable_errors:
        factory.enable_error_injection()
    
    return factory