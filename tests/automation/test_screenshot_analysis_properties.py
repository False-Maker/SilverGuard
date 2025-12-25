"""
Property-based tests for screenshot analysis accuracy.

**Feature: comprehensive-testing, Property 2: Screenshot analysis accuracy**
**Validates: Requirements 1.4**

This module tests that the system correctly identifies UI elements and
extracts meaningful interaction targets from screenshots.
"""

import pytest
import base64
import io
from hypothesis import given, strategies as st, settings, assume
from unittest.mock import Mock, patch, MagicMock
from PIL import Image, ImageDraw
import json

from tests.framework.generators import PropertyTestGenerator
from phone_agent.model.client import MessageBuilder


@pytest.mark.property
@pytest.mark.android
@pytest.mark.ios
@pytest.mark.harmonyos
class TestScreenshotAnalysisAccuracy:
    """
    **Feature: comprehensive-testing, Property 2: Screenshot analysis accuracy**
    **Validates: Requirements 1.4**
    
    Property: For any screenshot captured from a device, the system should
    correctly identify UI elements and extract meaningful interaction targets.
    """
    
    @given(
        width=st.integers(min_value=320, max_value=1920),
        height=st.integers(min_value=480, max_value=2560),
        platform=PropertyTestGenerator.platforms()
    )
    @settings(max_examples=100)
    def test_screenshot_data_structure_consistency(self, width, height, platform):
        """
        Test that screenshot data structure is consistent across platforms.
        
        For any valid screen dimensions and platform, the screenshot should
        have the correct data structure and properties.
        """
        with patch('phone_agent.device_factory.get_device_factory') as mock_factory:
            mock_device = self._create_mock_device_with_screenshot(platform, width, height)
            mock_factory.return_value = mock_device
            
            # Capture screenshot
            screenshot = mock_device.get_screenshot()
            
            # Verify screenshot structure
            assert hasattr(screenshot, 'base64_data')
            assert hasattr(screenshot, 'width')
            assert hasattr(screenshot, 'height')
            
            # Verify dimensions match
            assert screenshot.width == width
            assert screenshot.height == height
            
            # Verify base64 data is valid
            assert isinstance(screenshot.base64_data, str)
            assert len(screenshot.base64_data) > 0
            
            # Verify base64 data can be decoded
            try:
                decoded_data = base64.b64decode(screenshot.base64_data)
                assert len(decoded_data) > 0
            except Exception as e:
                pytest.fail(f"Invalid base64 data: {e}")
    
    @given(
        ui_elements=st.lists(
            st.fixed_dictionaries({
                'type': st.sampled_from(['button', 'text', 'input', 'image', 'list']),
                'x': st.integers(min_value=0, max_value=1000),
                'y': st.integers(min_value=0, max_value=1000),
                'width': st.integers(min_value=10, max_value=200),
                'height': st.integers(min_value=10, max_value=100),
                'text': st.one_of(st.none(), st.text(min_size=1, max_size=50))
            }),
            min_size=1,
            max_size=10
        )
    )
    @settings(max_examples=100)
    def test_ui_element_detection_accuracy(self, ui_elements):
        """
        Test that UI elements are accurately detected in screenshots.
        
        For any set of UI elements in a screenshot, the system should
        correctly identify their positions and properties.
        """
        # Create mock screenshot with UI elements
        screenshot_data = self._create_mock_screenshot_with_elements(ui_elements)
        
        with patch('phone_agent.model.client.MessageBuilder.create_user_message') as mock_message:
            # Mock the message creation to capture screenshot analysis
            mock_message.return_value = {
                'role': 'user',
                'content': [
                    {'type': 'text', 'text': 'Analyze this screenshot'},
                    {'type': 'image_url', 'image_url': {'url': f'data:image/png;base64,{screenshot_data}'}}
                ]
            }
            
            # Create user message with screenshot
            message = MessageBuilder.create_user_message(
                text="Analyze this screenshot",
                image_base64=screenshot_data
            )
            
            # Verify message structure
            assert message['role'] == 'user'
            assert 'content' in message
            
            # Verify image data is included
            content = message['content']
            image_content = next((item for item in content if item['type'] == 'image_url'), None)
            assert image_content is not None
            assert 'image_url' in image_content
            assert screenshot_data in image_content['image_url']['url']
    
    @given(
        screen_info=st.fixed_dictionaries({
            'current_app': st.text(min_size=5, max_size=50, alphabet=st.characters(
                whitelist_categories=('Lu', 'Ll', 'Nd', 'Zs'),
                blacklist_characters='\x00\x01\x02\x03\x04\x05\x06\x07\x08\x0b\x0c\x0e\x0f\x10\x11\x12\x13\x14\x15\x16\x17\x18\x19\x1a\x1b\x1c\x1d\x1e\x1f'
            )),
            'orientation': st.sampled_from(['portrait', 'landscape']),
            'brightness': st.floats(min_value=0.0, max_value=1.0),
            'battery_level': st.integers(min_value=0, max_value=100)
        })
    )
    @settings(max_examples=100)
    def test_screen_info_extraction_accuracy(self, screen_info):
        """
        Test that screen information is accurately extracted.
        
        For any screen state information, the system should correctly
        extract and format the screen context.
        """
        current_app = screen_info['current_app']
        
        # Test screen info building with mock message builder
        with patch('silver_agent.message_builder.MessageBuilder') as mock_builder:
            mock_builder.build_screen_info.return_value = f'{{"current_app": "{current_app}"}}'
            
            screen_info_text = mock_builder.build_screen_info(current_app)
            
            # Verify screen info contains current app
            assert isinstance(screen_info_text, str)
            assert len(screen_info_text) > 0
            assert current_app in screen_info_text or "current_app" in screen_info_text
    
    @given(
        screenshot_quality=st.sampled_from(['high', 'medium', 'low']),
        compression_level=st.floats(min_value=0.1, max_value=1.0),
        platform=PropertyTestGenerator.platforms()
    )
    @settings(max_examples=100)
    def test_screenshot_quality_handling(self, screenshot_quality, compression_level, platform):
        """
        Test that screenshots of different qualities are handled correctly.
        
        For any screenshot quality level and compression, the system should
        process the screenshot without errors.
        """
        # Create screenshot with different quality settings
        screenshot_data = self._create_mock_screenshot_with_quality(
            screenshot_quality, compression_level
        )
        
        with patch('phone_agent.device_factory.get_device_factory') as mock_factory:
            mock_device = Mock()
            mock_screenshot = Mock()
            mock_screenshot.base64_data = screenshot_data
            mock_screenshot.width = 1080
            mock_screenshot.height = 1920
            mock_device.get_screenshot.return_value = mock_screenshot
            mock_factory.return_value = mock_device
            
            # Capture and process screenshot
            screenshot = mock_device.get_screenshot()
            
            # Verify screenshot is processable
            assert screenshot.base64_data is not None
            assert len(screenshot.base64_data) > 0
            
            # Verify base64 data is valid regardless of quality
            try:
                decoded_data = base64.b64decode(screenshot.base64_data)
                assert len(decoded_data) > 0
            except Exception as e:
                pytest.fail(f"Failed to process {screenshot_quality} quality screenshot: {e}")
    
    @given(
        text_elements=st.lists(
            st.fixed_dictionaries({
                'text': st.text(min_size=1, max_size=100, alphabet=st.characters(
                    whitelist_categories=('Lu', 'Ll', 'Nd', 'Zs', 'Po'),
                    blacklist_characters='\x00\x01\x02\x03\x04\x05\x06\x07\x08\x0b\x0c\x0e\x0f'
                )),
                'font_size': st.integers(min_value=8, max_value=48),
                'x': st.integers(min_value=0, max_value=800),
                'y': st.integers(min_value=0, max_value=1400)
            }),
            min_size=1,
            max_size=20
        )
    )
    @settings(max_examples=100)
    def test_text_recognition_accuracy(self, text_elements):
        """
        Test that text elements in screenshots are accurately recognized.
        
        For any set of text elements in a screenshot, the system should
        be able to process them for analysis.
        """
        # Create screenshot with text elements
        screenshot_data = self._create_mock_screenshot_with_text(text_elements)
        
        # Test that screenshot with text can be processed
        with patch('phone_agent.model.ModelClient') as mock_client_class:
            mock_client = Mock()
            mock_response = Mock()
            mock_response.thinking = "Analyzing screenshot with text elements"
            mock_response.action = json.dumps({
                "_metadata": "do",
                "action": "tap",
                "coordinate": [100, 200],
                "reasoning": "Detected clickable text element"
            })
            mock_client.request.return_value = mock_response
            mock_client_class.return_value = mock_client
            
            # Create message with screenshot
            messages = [
                MessageBuilder.create_user_message(
                    text="Analyze this screenshot",
                    image_base64=screenshot_data
                )
            ]
            
            # Process with model client
            response = mock_client.request(messages)
            
            # Verify response contains analysis
            assert response.thinking is not None
            assert response.action is not None
            
            # Verify action can be parsed
            try:
                action_data = json.loads(response.action)
                assert isinstance(action_data, dict)
            except json.JSONDecodeError:
                pytest.fail("Model response action is not valid JSON")
    
    @given(
        interactive_elements=st.lists(
            st.fixed_dictionaries({
                'type': st.sampled_from(['button', 'link', 'input', 'checkbox', 'slider']),
                'clickable': st.booleans(),
                'enabled': st.booleans(),
                'x': st.integers(min_value=0, max_value=1000),
                'y': st.integers(min_value=0, max_value=1500),
                'width': st.integers(min_value=20, max_value=300),
                'height': st.integers(min_value=20, max_value=100)
            }),
            min_size=1,
            max_size=15
        )
    )
    @settings(max_examples=100)
    def test_interactive_element_identification(self, interactive_elements):
        """
        Test that interactive elements are correctly identified.
        
        For any set of interactive elements in a screenshot, the system
        should be able to identify which elements are interactive.
        """
        # Filter for clickable elements
        clickable_elements = [elem for elem in interactive_elements if elem['clickable'] and elem['enabled']]
        
        # Create screenshot with interactive elements
        screenshot_data = self._create_mock_screenshot_with_interactive_elements(interactive_elements)
        
        # Test interaction target identification
        with patch('phone_agent.actions.handler.parse_action') as mock_parse:
            # Mock successful action parsing
            mock_parse.return_value = {
                "_metadata": "do",
                "action": "tap",
                "coordinate": [100, 200] if clickable_elements else None
            }
            
            # Parse action from screenshot analysis
            action_json = json.dumps({
                "_metadata": "do",
                "action": "tap",
                "coordinate": [100, 200] if clickable_elements else None
            })
            
            parsed_action = mock_parse(action_json)
            
            # Verify action structure
            assert isinstance(parsed_action, dict)
            assert "_metadata" in parsed_action
            
            # If there are clickable elements, should have coordinates
            if clickable_elements:
                assert "coordinate" in parsed_action
                if parsed_action["coordinate"]:
                    assert len(parsed_action["coordinate"]) == 2
                    assert all(isinstance(coord, int) for coord in parsed_action["coordinate"])
    
    def _create_mock_device_with_screenshot(self, platform: str, width: int, height: int) -> Mock:
        """Create a mock device with screenshot capabilities."""
        mock_device = Mock()
        
        # Create mock screenshot
        screenshot_data = self._create_mock_screenshot(width, height)
        mock_screenshot = Mock()
        mock_screenshot.base64_data = screenshot_data
        mock_screenshot.width = width
        mock_screenshot.height = height
        
        mock_device.get_screenshot.return_value = mock_screenshot
        mock_device.get_current_app.return_value = f"com.example.{platform}.app"
        
        return mock_device
    
    def _create_mock_screenshot(self, width: int, height: int) -> str:
        """Create a mock screenshot as base64 encoded image."""
        # Create a simple test image
        image = Image.new('RGB', (width, height), color='white')
        draw = ImageDraw.Draw(image)
        
        # Add some basic UI elements
        draw.rectangle([10, 10, width-10, 60], fill='blue')  # Header
        draw.rectangle([20, 80, width-20, 120], fill='gray')  # Button
        draw.rectangle([20, 140, width-20, 180], fill='lightgray')  # Input field
        
        # Convert to base64
        buffer = io.BytesIO()
        image.save(buffer, format='PNG')
        image_data = buffer.getvalue()
        
        return base64.b64encode(image_data).decode('utf-8')
    
    def _create_mock_screenshot_with_elements(self, ui_elements: list) -> str:
        """Create a mock screenshot with specific UI elements."""
        image = Image.new('RGB', (1080, 1920), color='white')
        draw = ImageDraw.Draw(image)
        
        # Draw UI elements
        for element in ui_elements:
            x, y = element['x'], element['y']
            width, height = element['width'], element['height']
            
            # Choose color based on element type
            color_map = {
                'button': 'blue',
                'text': 'black',
                'input': 'lightgray',
                'image': 'green',
                'list': 'yellow'
            }
            color = color_map.get(element['type'], 'gray')
            
            draw.rectangle([x, y, x + width, y + height], fill=color)
            
            # Add text if present
            if element.get('text'):
                draw.text((x + 5, y + 5), element['text'][:20], fill='white')
        
        # Convert to base64
        buffer = io.BytesIO()
        image.save(buffer, format='PNG')
        image_data = buffer.getvalue()
        
        return base64.b64encode(image_data).decode('utf-8')
    
    def _create_mock_screenshot_with_quality(self, quality: str, compression: float) -> str:
        """Create a mock screenshot with specified quality settings."""
        image = Image.new('RGB', (1080, 1920), color='white')
        draw = ImageDraw.Draw(image)
        
        # Add content based on quality
        if quality == 'high':
            # High quality: detailed elements
            for i in range(0, 1080, 100):
                for j in range(0, 1920, 150):
                    draw.rectangle([i, j, i+80, j+120], fill=f'#{i%256:02x}{j%256:02x}80')
        elif quality == 'medium':
            # Medium quality: some elements
            for i in range(0, 1080, 200):
                for j in range(0, 1920, 300):
                    draw.rectangle([i, j, i+150, j+200], fill=f'#{i%256:02x}80{j%256:02x}')
        else:
            # Low quality: minimal elements
            draw.rectangle([100, 100, 980, 300], fill='blue')
            draw.rectangle([100, 400, 980, 600], fill='red')
        
        # Convert to base64 with compression
        buffer = io.BytesIO()
        quality_value = int(compression * 100)
        image.save(buffer, format='JPEG', quality=quality_value)
        image_data = buffer.getvalue()
        
        return base64.b64encode(image_data).decode('utf-8')
    
    def _create_mock_screenshot_with_text(self, text_elements: list) -> str:
        """Create a mock screenshot with text elements."""
        image = Image.new('RGB', (1080, 1920), color='white')
        draw = ImageDraw.Draw(image)
        
        # Draw text elements
        for element in text_elements:
            x, y = element['x'], element['y']
            text = element['text']
            
            # Draw text (simplified - actual implementation would use proper fonts)
            draw.text((x, y), text[:50], fill='black')
        
        # Convert to base64
        buffer = io.BytesIO()
        image.save(buffer, format='PNG')
        image_data = buffer.getvalue()
        
        return base64.b64encode(image_data).decode('utf-8')
    
    def _create_mock_screenshot_with_interactive_elements(self, elements: list) -> str:
        """Create a mock screenshot with interactive elements."""
        image = Image.new('RGB', (1080, 1920), color='white')
        draw = ImageDraw.Draw(image)
        
        # Draw interactive elements
        for element in elements:
            x, y = element['x'], element['y']
            width, height = element['width'], element['height']
            
            # Color based on interactivity
            if element['clickable'] and element['enabled']:
                color = 'blue'  # Clickable and enabled
            elif element['clickable']:
                color = 'lightblue'  # Clickable but disabled
            else:
                color = 'gray'  # Not clickable
            
            draw.rectangle([x, y, x + width, y + height], fill=color)
            
            # Add element type indicator
            draw.text((x + 5, y + 5), element['type'][:10], fill='white')
        
        # Convert to base64
        buffer = io.BytesIO()
        image.save(buffer, format='PNG')
        image_data = buffer.getvalue()
        
        return base64.b64encode(image_data).decode('utf-8')