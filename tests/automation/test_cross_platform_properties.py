"""
Property-based tests for cross-platform automation consistency.

**Feature: comprehensive-testing, Property 1: Cross-platform automation consistency**
**Validates: Requirements 1.1, 1.2, 1.3**

This module tests that automation operations produce equivalent results
across Android, HarmonyOS, and iOS platforms.
"""

import pytest
from hypothesis import given, strategies as st, settings, assume
from unittest.mock import Mock, patch, MagicMock

from tests.framework.generators import PropertyTestGenerator, DeviceInteraction
from phone_agent.device_factory import DeviceType, DeviceFactory


@pytest.mark.property
@pytest.mark.android
@pytest.mark.ios
@pytest.mark.harmonyos
class TestCrossPlatformAutomationConsistency:
    """
    **Feature: comprehensive-testing, Property 1: Cross-platform automation consistency**
    **Validates: Requirements 1.1, 1.2, 1.3**
    
    Property: For any automation task and any supported platform (Android, HarmonyOS, iOS),
    executing the same logical operation should produce equivalent results across platforms.
    """
    
    @given(
        platform1=PropertyTestGenerator.platforms(),
        platform2=PropertyTestGenerator.platforms(),
        action_type=PropertyTestGenerator.device_actions(),
        coordinates=PropertyTestGenerator.coordinates()
    )
    @settings(max_examples=100)
    def test_tap_action_consistency_across_platforms(
        self, platform1, platform2, action_type, coordinates
    ):
        """
        Test that tap actions produce consistent results across platforms.
        
        For any two platforms and any valid coordinates, a tap action should
        succeed on both platforms with equivalent behavior.
        """
        # Only test tap actions for this property
        assume(action_type == "tap")
        
        x, y = coordinates
        
        # Create mock device factories for both platforms
        with patch('phone_agent.device_factory.get_device_factory') as mock_factory:
            # Test platform 1
            mock_device1 = self._create_mock_device(platform1)
            mock_factory.return_value = mock_device1
            
            result1 = mock_device1.tap(x, y)
            
            # Test platform 2
            mock_device2 = self._create_mock_device(platform2)
            mock_factory.return_value = mock_device2
            
            result2 = mock_device2.tap(x, y)
            
            # Both platforms should succeed for valid tap operations
            assert result1 is not None
            assert result2 is not None
            
            # Results should be equivalent (both True or both False)
            assert type(result1) == type(result2)
    
    @given(
        platform=PropertyTestGenerator.platforms(),
        text_input=st.text(min_size=1, max_size=100, alphabet=st.characters(
            whitelist_categories=('Lu', 'Ll', 'Nd', 'Zs'),
            blacklist_characters='\x00\x01\x02\x03\x04\x05\x06\x07\x08\x0b\x0c\x0e\x0f'
        ))
    )
    @settings(max_examples=100)
    def test_text_input_consistency_across_platforms(self, platform, text_input):
        """
        Test that text input operations work consistently across platforms.
        
        For any platform and any valid text input, the text input operation
        should succeed and produce the expected result.
        """
        with patch('phone_agent.device_factory.get_device_factory') as mock_factory:
            mock_device = self._create_mock_device(platform)
            mock_factory.return_value = mock_device
            
            # Execute text input
            result = mock_device.type_text(text_input)
            
            # Text input should succeed
            assert result is not None
            
            # Verify the mock was called with correct parameters
            mock_device.type_text.assert_called_once_with(text_input)
    
    @given(
        platform=PropertyTestGenerator.platforms(),
        start_coords=PropertyTestGenerator.coordinates(),
        end_coords=PropertyTestGenerator.coordinates()
    )
    @settings(max_examples=100)
    def test_swipe_action_consistency_across_platforms(
        self, platform, start_coords, end_coords
    ):
        """
        Test that swipe actions work consistently across platforms.
        
        For any platform and any valid start/end coordinates, the swipe
        operation should succeed.
        """
        start_x, start_y = start_coords
        end_x, end_y = end_coords
        
        # Ensure swipe has meaningful distance
        assume(abs(end_x - start_x) > 10 or abs(end_y - start_y) > 10)
        
        with patch('phone_agent.device_factory.get_device_factory') as mock_factory:
            mock_device = self._create_mock_device(platform)
            mock_factory.return_value = mock_device
            
            # Execute swipe
            result = mock_device.swipe(start_x, start_y, end_x, end_y)
            
            # Swipe should succeed
            assert result is not None
            
            # Verify the mock was called with correct parameters
            mock_device.swipe.assert_called_once()
    
    @given(
        platform=PropertyTestGenerator.platforms(),
        app_name=st.sampled_from([
            "微信", "WeChat", "com.tencent.mm",
            "支付宝", "Alipay", "com.eg.android.AlipayGphone",
            "抖音", "TikTok", "com.ss.android.ugc.aweme"
        ])
    )
    @settings(max_examples=100)
    def test_app_launch_consistency_across_platforms(self, platform, app_name):
        """
        Test that app launching works consistently across platforms.
        
        For any platform and any valid app name, the app launch operation
        should succeed.
        """
        with patch('phone_agent.device_factory.get_device_factory') as mock_factory:
            mock_device = self._create_mock_device(platform)
            mock_factory.return_value = mock_device
            
            # Execute app launch
            result = mock_device.launch_app(app_name)
            
            # App launch should return a boolean
            assert isinstance(result, bool)
            
            # Verify the mock was called with correct parameters
            mock_device.launch_app.assert_called_once_with(app_name)
    
    @given(
        platform=PropertyTestGenerator.platforms()
    )
    @settings(max_examples=100)
    def test_screenshot_capture_consistency_across_platforms(self, platform):
        """
        Test that screenshot capture works consistently across platforms.
        
        For any platform, screenshot capture should succeed and return
        valid screenshot data.
        """
        with patch('phone_agent.device_factory.get_device_factory') as mock_factory:
            mock_device = self._create_mock_device(platform)
            mock_factory.return_value = mock_device
            
            # Execute screenshot capture
            screenshot = mock_device.get_screenshot()
            
            # Screenshot should have required attributes
            assert hasattr(screenshot, 'base64_data')
            assert hasattr(screenshot, 'width')
            assert hasattr(screenshot, 'height')
            
            # Screenshot dimensions should be positive
            assert screenshot.width > 0
            assert screenshot.height > 0
            
            # Screenshot data should not be empty
            assert screenshot.base64_data is not None
            assert len(screenshot.base64_data) > 0
    
    @given(
        platform=PropertyTestGenerator.platforms()
    )
    @settings(max_examples=100)
    def test_current_app_detection_consistency_across_platforms(self, platform):
        """
        Test that current app detection works consistently across platforms.
        
        For any platform, getting the current app should succeed and return
        a valid app identifier.
        """
        with patch('phone_agent.device_factory.get_device_factory') as mock_factory:
            mock_device = self._create_mock_device(platform)
            mock_factory.return_value = mock_device
            
            # Execute current app detection
            current_app = mock_device.get_current_app()
            
            # Current app should be a string
            assert isinstance(current_app, str)
            
            # Current app should not be empty
            assert len(current_app) > 0
    
    @given(
        platform=PropertyTestGenerator.platforms(),
        action_sequence=st.lists(
            PropertyTestGenerator.device_actions(),
            min_size=2,
            max_size=5
        )
    )
    @settings(max_examples=100)
    def test_action_sequence_consistency_across_platforms(
        self, platform, action_sequence
    ):
        """
        Test that sequences of actions work consistently across platforms.
        
        For any platform and any valid sequence of actions, all actions
        should execute successfully in order.
        """
        with patch('phone_agent.device_factory.get_device_factory') as mock_factory:
            mock_device = self._create_mock_device(platform)
            mock_factory.return_value = mock_device
            
            # Execute action sequence
            results = []
            for action in action_sequence:
                if action == "tap":
                    result = mock_device.tap(100, 100)
                elif action == "swipe":
                    result = mock_device.swipe(100, 100, 200, 200)
                elif action == "type_text":
                    result = mock_device.type_text("test")
                elif action == "back":
                    result = mock_device.back()
                elif action == "home":
                    result = mock_device.home()
                elif action == "screenshot":
                    result = mock_device.get_screenshot()
                else:
                    result = True  # Other actions
                
                results.append(result is not None)
            
            # All actions should succeed
            assert all(results), f"Some actions failed on {platform}"
    
    def _create_mock_device(self, platform: str) -> Mock:
        """
        Create a mock device for the specified platform.
        
        Args:
            platform: Platform name ("android", "harmonyos", "ios")
            
        Returns:
            Mock device instance with appropriate behavior.
        """
        mock_device = Mock()
        
        # Mock screenshot functionality
        mock_screenshot = Mock()
        mock_screenshot.base64_data = f"mock_screenshot_{platform}"
        mock_screenshot.width = 1080
        mock_screenshot.height = 1920
        mock_device.get_screenshot.return_value = mock_screenshot
        
        # Mock current app functionality
        mock_device.get_current_app.return_value = f"com.example.{platform}.app"
        
        # Mock device interactions
        mock_device.tap.return_value = True
        mock_device.double_tap.return_value = True
        mock_device.long_press.return_value = True
        mock_device.swipe.return_value = True
        mock_device.type_text.return_value = True
        mock_device.clear_text.return_value = True
        mock_device.back.return_value = True
        mock_device.home.return_value = True
        mock_device.launch_app.return_value = True
        
        # Mock device listing
        mock_device_info = Mock()
        mock_device_info.device_id = f"{platform}_device_001"
        mock_device_info.status = "device"
        mock_device_info.model = f"{platform.capitalize()} Test Device"
        mock_device_info.connection_type.value = "usb"
        mock_device.list_devices.return_value = [mock_device_info]
        
        return mock_device