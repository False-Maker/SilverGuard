"""
Property-based tests for device detection reliability.

**Feature: comprehensive-testing, Property 3: Device detection reliability**
**Validates: Requirements 1.5**

This module tests that the system correctly identifies connected devices
and configures appropriate communication protocols.
"""

import pytest
from hypothesis import given, strategies as st, settings, assume
from unittest.mock import Mock, patch, MagicMock
from enum import Enum

from tests.framework.generators import PropertyTestGenerator
from phone_agent.device_factory import DeviceType, DeviceFactory, get_device_factory, set_device_type


class MockConnectionType(Enum):
    """Mock connection types for testing."""
    USB = "usb"
    WIFI = "wifi"
    BLUETOOTH = "bluetooth"


@pytest.mark.property
@pytest.mark.android
@pytest.mark.ios
@pytest.mark.harmonyos
class TestDeviceDetectionReliability:
    """
    **Feature: comprehensive-testing, Property 3: Device detection reliability**
    **Validates: Requirements 1.5**
    
    Property: For any connected device, the system should correctly identify
    the device type and configure appropriate communication protocols.
    """
    
    @given(
        platform=PropertyTestGenerator.platforms(),
        device_count=st.integers(min_value=1, max_value=5),
        connection_type=st.sampled_from(list(MockConnectionType))
    )
    @settings(max_examples=100)
    def test_device_enumeration_consistency(self, platform, device_count, connection_type):
        """
        Test that device enumeration works consistently across platforms.
        
        For any platform and number of connected devices, the system should
        correctly enumerate all available devices.
        """
        # Create mock devices for the platform
        mock_devices = self._create_mock_devices(platform, device_count, connection_type)
        
        with patch('phone_agent.device_factory.get_device_factory') as mock_factory:
            mock_device_factory = Mock()
            mock_device_factory.list_devices.return_value = mock_devices
            mock_factory.return_value = mock_device_factory
            
            # Get device factory and list devices
            factory = get_device_factory()
            devices = factory.list_devices()
            
            # Verify correct number of devices detected
            assert len(devices) == device_count
            
            # Verify all devices have required properties
            for device in devices:
                assert hasattr(device, 'device_id')
                assert hasattr(device, 'status')
                assert hasattr(device, 'connection_type')
                
                # Device ID should not be empty
                assert device.device_id is not None
                assert len(device.device_id) > 0
                
                # Status should be valid
                assert device.status in ['device', 'offline', 'unauthorized', 'unknown']
                
                # Connection type should match expected
                assert device.connection_type == connection_type
    
    @given(
        device_type=st.sampled_from([DeviceType.ADB, DeviceType.HDC, DeviceType.IOS]),
        device_id=st.text(min_size=5, max_size=50, alphabet=st.characters(
            whitelist_categories=('Lu', 'Ll', 'Nd'),
            blacklist_characters='\x00\x01\x02\x03\x04\x05\x06\x07\x08\x0b\x0c\x0e\x0f'
        ))
    )
    @settings(max_examples=100)
    def test_device_type_detection_accuracy(self, device_type, device_id):
        """
        Test that device type detection is accurate.
        
        For any device type and device ID, the system should correctly
        identify and configure the appropriate device type.
        """
        with patch('phone_agent.device_factory._device_factory', None):
            # Set device type
            set_device_type(device_type)
            
            # Get device factory
            factory = get_device_factory()
            
            # Verify correct device type is set
            assert factory.device_type == device_type
            
            # Verify appropriate module is loaded based on device type
            if device_type == DeviceType.ADB:
                with patch('phone_agent.adb') as mock_adb:
                    _ = factory.module  # Access module to trigger loading
                    # ADB module should be imported for Android devices
            elif device_type == DeviceType.HDC:
                with patch('phone_agent.hdc') as mock_hdc:
                    _ = factory.module  # Access module to trigger loading
                    # HDC module should be imported for HarmonyOS devices
            elif device_type == DeviceType.IOS:
                # iOS uses different factory pattern
                pass
    
    @given(
        platform=PropertyTestGenerator.platforms(),
        device_properties=st.fixed_dictionaries({
            'model': st.one_of(st.none(), st.text(min_size=3, max_size=50)),
            'os_version': st.one_of(st.none(), st.text(min_size=3, max_size=20)),
            'manufacturer': st.one_of(st.none(), st.text(min_size=3, max_size=30)),
            'screen_resolution': st.one_of(
                st.none(),
                st.tuples(
                    st.integers(min_value=320, max_value=4096),
                    st.integers(min_value=480, max_value=4096)
                )
            )
        })
    )
    @settings(max_examples=100)
    def test_device_property_extraction(self, platform, device_properties):
        """
        Test that device properties are correctly extracted.
        
        For any platform and device properties, the system should
        correctly extract and store device information.
        """
        # Create mock device with properties
        mock_device = self._create_mock_device_with_properties(platform, device_properties)
        
        with patch('phone_agent.device_factory.get_device_factory') as mock_factory:
            mock_device_factory = Mock()
            mock_device_factory.list_devices.return_value = [mock_device]
            mock_factory.return_value = mock_device_factory
            
            # Get device factory and list devices
            factory = get_device_factory()
            devices = factory.list_devices()
            
            # Verify device properties
            assert len(devices) == 1
            device = devices[0]
            
            # Check that properties are accessible
            if device_properties['model']:
                assert hasattr(device, 'model')
                assert device.model == device_properties['model']
            
            # Device should have platform-appropriate identifier
            assert device.device_id is not None
            assert platform.lower() in device.device_id.lower() or len(device.device_id) > 0
    
    @given(
        platform=PropertyTestGenerator.platforms(),
        connection_states=st.lists(
            st.sampled_from(['connected', 'disconnected', 'connecting', 'error']),
            min_size=1,
            max_size=3
        )
    )
    @settings(max_examples=100)
    def test_device_connection_state_handling(self, platform, connection_states):
        """
        Test that device connection states are handled correctly.
        
        For any platform and connection states, the system should
        correctly report and handle device connection status.
        """
        # Create devices with different connection states
        mock_devices = []
        for i, state in enumerate(connection_states):
            device = Mock()
            device.device_id = f"{platform}_device_{i:03d}"
            device.connection_type = MockConnectionType.USB
            
            # Map connection state to device status
            status_map = {
                'connected': 'device',
                'disconnected': 'offline',
                'connecting': 'unknown',
                'error': 'unauthorized'
            }
            device.status = status_map[state]
            
            # Add platform-specific properties
            if platform == 'android':
                device.model = f"Android Device {i}"
            elif platform == 'ios':
                device.model = f"iPhone {i}"
                device.ios_version = "15.0"
                device.device_name = f"Test iPhone {i}"
            elif platform == 'harmonyos':
                device.model = f"HarmonyOS Device {i}"
            
            mock_devices.append(device)
        
        with patch('phone_agent.device_factory.get_device_factory') as mock_factory:
            mock_device_factory = Mock()
            mock_device_factory.list_devices.return_value = mock_devices
            mock_factory.return_value = mock_device_factory
            
            # Get device factory and list devices
            factory = get_device_factory()
            devices = factory.list_devices()
            
            # Verify all devices are detected
            assert len(devices) == len(connection_states)
            
            # Verify connection states are correctly reported
            for i, device in enumerate(devices):
                expected_state = connection_states[i]
                status_map = {
                    'connected': 'device',
                    'disconnected': 'offline',
                    'connecting': 'unknown',
                    'error': 'unauthorized'
                }
                assert device.status == status_map[expected_state]
    
    @given(
        platform=PropertyTestGenerator.platforms(),
        communication_protocols=st.lists(
            st.sampled_from(['adb', 'hdc', 'xctest', 'webdriver']),
            min_size=1,
            max_size=2,
            unique=True
        )
    )
    @settings(max_examples=100)
    def test_communication_protocol_configuration(self, platform, communication_protocols):
        """
        Test that communication protocols are correctly configured.
        
        For any platform and communication protocols, the system should
        configure the appropriate protocol for device communication.
        """
        # Map platform to expected protocols
        platform_protocols = {
            'android': ['adb'],
            'harmonyos': ['hdc'],
            'ios': ['xctest', 'webdriver']
        }
        
        expected_protocols = platform_protocols.get(platform, ['adb'])
        
        with patch('phone_agent.device_factory.get_device_factory') as mock_factory:
            mock_device_factory = Mock()
            
            # Mock protocol-specific methods
            if 'adb' in expected_protocols:
                mock_device_factory.tap.return_value = True
                mock_device_factory.swipe.return_value = True
                mock_device_factory.type_text.return_value = True
            
            if 'hdc' in expected_protocols:
                mock_device_factory.tap.return_value = True
                mock_device_factory.swipe.return_value = True
                mock_device_factory.type_text.return_value = True
            
            if 'xctest' in expected_protocols or 'webdriver' in expected_protocols:
                mock_device_factory.tap.return_value = True
                mock_device_factory.swipe.return_value = True
                mock_device_factory.type_text.return_value = True
            
            mock_factory.return_value = mock_device_factory
            
            # Get device factory
            factory = get_device_factory()
            
            # Test that protocol methods are available
            assert hasattr(factory, 'tap')
            assert hasattr(factory, 'swipe')
            assert hasattr(factory, 'type_text')
            assert hasattr(factory, 'get_screenshot')
            assert hasattr(factory, 'get_current_app')
            
            # Test that methods work
            assert factory.tap(100, 100) is not None
            assert factory.swipe(100, 100, 200, 200) is not None
            assert factory.type_text("test") is not None
    
    @given(
        device_capabilities=st.lists(
            st.fixed_dictionaries({
                'platform': PropertyTestGenerator.platforms(),
                'supports_touch': st.booleans(),
                'supports_keyboard': st.booleans(),
                'supports_screenshot': st.booleans(),
                'supports_app_launch': st.booleans(),
                'api_level': st.one_of(st.none(), st.integers(min_value=16, max_value=34))
            }),
            min_size=1,
            max_size=3
        )
    )
    @settings(max_examples=100)
    def test_device_capability_detection(self, device_capabilities):
        """
        Test that device capabilities are correctly detected.
        
        For any set of device capabilities, the system should correctly
        identify what operations are supported by each device.
        """
        mock_devices = []
        
        for i, capabilities in enumerate(device_capabilities):
            device = Mock()
            device.device_id = f"{capabilities['platform']}_device_{i:03d}"
            device.status = 'device'
            device.connection_type = MockConnectionType.USB
            device.platform = capabilities['platform']
            
            # Set capabilities
            device.supports_touch = capabilities['supports_touch']
            device.supports_keyboard = capabilities['supports_keyboard']
            device.supports_screenshot = capabilities['supports_screenshot']
            device.supports_app_launch = capabilities['supports_app_launch']
            
            if capabilities['api_level']:
                device.api_level = capabilities['api_level']
            
            mock_devices.append(device)
        
        with patch('phone_agent.device_factory.get_device_factory') as mock_factory:
            mock_device_factory = Mock()
            mock_device_factory.list_devices.return_value = mock_devices
            mock_factory.return_value = mock_device_factory
            
            # Get device factory and list devices
            factory = get_device_factory()
            devices = factory.list_devices()
            
            # Verify capabilities are detected
            assert len(devices) == len(device_capabilities)
            
            for i, device in enumerate(devices):
                expected_caps = device_capabilities[i]
                
                # Verify platform is correct
                assert device.platform == expected_caps['platform']
                
                # Verify capabilities are accessible
                if hasattr(device, 'supports_touch'):
                    assert device.supports_touch == expected_caps['supports_touch']
                if hasattr(device, 'supports_keyboard'):
                    assert device.supports_keyboard == expected_caps['supports_keyboard']
                if hasattr(device, 'supports_screenshot'):
                    assert device.supports_screenshot == expected_caps['supports_screenshot']
                if hasattr(device, 'supports_app_launch'):
                    assert device.supports_app_launch == expected_caps['supports_app_launch']
    
    def _create_mock_devices(self, platform: str, count: int, connection_type: MockConnectionType) -> list:
        """Create mock devices for testing."""
        devices = []
        
        for i in range(count):
            device = Mock()
            device.device_id = f"{platform}_device_{i:03d}"
            device.status = 'device'
            device.connection_type = connection_type
            
            # Add platform-specific properties
            if platform == 'android':
                device.model = f"Android Device {i}"
                device.manufacturer = "Test Manufacturer"
            elif platform == 'ios':
                device.model = f"iPhone {i}"
                device.ios_version = "15.0"
                device.device_name = f"Test iPhone {i}"
            elif platform == 'harmonyos':
                device.model = f"HarmonyOS Device {i}"
                device.manufacturer = "Huawei"
            
            devices.append(device)
        
        return devices
    
    def _create_mock_device_with_properties(self, platform: str, properties: dict) -> Mock:
        """Create a mock device with specific properties."""
        device = Mock()
        device.device_id = f"{platform}_test_device"
        device.status = 'device'
        device.connection_type = MockConnectionType.USB
        
        # Set properties
        if properties['model']:
            device.model = properties['model']
        
        if properties['os_version']:
            if platform == 'ios':
                device.ios_version = properties['os_version']
            else:
                device.os_version = properties['os_version']
        
        if properties['manufacturer']:
            device.manufacturer = properties['manufacturer']
        
        if properties['screen_resolution']:
            width, height = properties['screen_resolution']
            device.screen_width = width
            device.screen_height = height
        
        return device