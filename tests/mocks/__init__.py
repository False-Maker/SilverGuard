"""
Mock services and factories for SilverGuard testing.

This package provides comprehensive mock implementations of all external
dependencies to enable thorough testing without real devices or services.
"""

from .device_factory import (
    MockDeviceFactory,
    MockDeviceInfo,
    MockConnectionType,
    MockDeviceType,
    AndroidAutomationTester,
    HarmonyOSAutomationTester,
    iOSAutomationTester,
    create_mock_device_factory,
)

from .services import (
    MockASRProvider,
    MockTTSProvider,
    MockModelClient,
    MockSafetyDetector,
    MockMessageBuilder,
    MockASRResult,
    MockTTSResult,
    create_mock_services,
    configure_mock_services,
)

__all__ = [
    # Device factory mocks
    "MockDeviceFactory",
    "MockDeviceInfo", 
    "MockConnectionType",
    "MockDeviceType",
    "AndroidAutomationTester",
    "HarmonyOSAutomationTester",
    "iOSAutomationTester",
    "create_mock_device_factory",
    
    # Service mocks
    "MockASRProvider",
    "MockTTSProvider", 
    "MockModelClient",
    "MockSafetyDetector",
    "MockMessageBuilder",
    "MockASRResult",
    "MockTTSResult",
    "create_mock_services",
    "configure_mock_services",
]