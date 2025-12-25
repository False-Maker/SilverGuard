"""
Mock services for comprehensive SilverGuard testing.

This module provides mock implementations of all external services and dependencies
to enable testing without real devices, ASR providers, or AI models.
"""

import json
import random
import time
from typing import Any, Dict, List, Optional, Tuple
from unittest.mock import Mock, MagicMock
from dataclasses import dataclass

from .device_factory import MockDeviceFactory, MockDeviceInfo, MockConnectionType


@dataclass
class MockASRResult:
    """Mock ASR recognition result."""
    text: str
    confidence: float
    language: str
    dialect: Optional[str] = None
    processing_time_ms: float = 0.0


@dataclass
class MockTTSResult:
    """Mock TTS synthesis result."""
    audio_data: bytes
    duration_ms: float
    sample_rate: int = 16000
    format: str = "wav"


class MockASRProvider:
    """Mock ASR provider for testing voice recognition."""
    
    def __init__(self, provider_name: str = "mock_asr"):
        """
        Initialize mock ASR provider.
        
        Args:
            provider_name: Name of the ASR provider.
        """
        self.provider_name = provider_name
        self.available = True
        self.error_rate = 0.0
        
        # Mock recognition patterns
        self.recognition_patterns = {
            "打开微信": MockASRResult("打开微信", 0.95, "zh-CN", "mandarin"),
            "发送消息": MockASRResult("发送消息", 0.92, "zh-CN", "mandarin"),
            "搜索天气": MockASRResult("搜索天气", 0.88, "zh-CN", "mandarin"),
            "播放音乐": MockASRResult("播放音乐", 0.90, "zh-CN", "mandarin"),
            "拍照": MockASRResult("拍照", 0.96, "zh-CN", "mandarin"),
        }
    
    def set_error_rate(self, error_rate: float) -> None:
        """Set error rate for testing robustness."""
        self.error_rate = max(0.0, min(1.0, error_rate))
    
    def recognize_audio(self, audio_data: bytes, language: str = "zh-CN") -> MockASRResult:
        """
        Mock audio recognition.
        
        Args:
            audio_data: Audio data to recognize.
            language: Target language.
            
        Returns:
            Mock ASR result.
        """
        if not self.available or random.random() < self.error_rate:
            raise RuntimeError(f"ASR recognition failed ({self.provider_name})")
        
        # Simulate processing time
        processing_time = random.uniform(100, 500)
        time.sleep(processing_time / 1000.0)
        
        # Return random recognition result
        result = random.choice(list(self.recognition_patterns.values()))
        result.processing_time_ms = processing_time
        return result
    
    def recognize_text(self, text: str, language: str = "zh-CN") -> MockASRResult:
        """
        Mock text-based recognition (for testing).
        
        Args:
            text: Text to "recognize".
            language: Target language.
            
        Returns:
            Mock ASR result.
        """
        if not self.available or random.random() < self.error_rate:
            raise RuntimeError(f"ASR recognition failed ({self.provider_name})")
        
        if text in self.recognition_patterns:
            result = self.recognition_patterns[text]
        else:
            # Generate mock result for unknown text
            confidence = random.uniform(0.7, 0.95)
            result = MockASRResult(text, confidence, language, "mandarin")
        
        result.processing_time_ms = random.uniform(50, 200)
        return result


class MockTTSProvider:
    """Mock TTS provider for testing voice synthesis."""
    
    def __init__(self, provider_name: str = "mock_tts"):
        """
        Initialize mock TTS provider.
        
        Args:
            provider_name: Name of the TTS provider.
        """
        self.provider_name = provider_name
        self.available = True
        self.error_rate = 0.0
    
    def set_error_rate(self, error_rate: float) -> None:
        """Set error rate for testing robustness."""
        self.error_rate = max(0.0, min(1.0, error_rate))
    
    def synthesize_text(self, text: str, voice: str = "default") -> MockTTSResult:
        """
        Mock text synthesis.
        
        Args:
            text: Text to synthesize.
            voice: Voice to use.
            
        Returns:
            Mock TTS result.
        """
        if not self.available or random.random() < self.error_rate:
            raise RuntimeError(f"TTS synthesis failed ({self.provider_name})")
        
        # Simulate synthesis time
        synthesis_time = len(text) * 50  # 50ms per character
        time.sleep(synthesis_time / 1000.0)
        
        # Generate mock audio data
        duration_ms = len(text) * 100  # 100ms per character
        audio_data = b"mock_audio_data" * (duration_ms // 10)
        
        return MockTTSResult(
            audio_data=audio_data,
            duration_ms=duration_ms,
            sample_rate=16000,
            format="wav"
        )


class MockModelClient:
    """Mock AI model client for testing model interactions."""
    
    def __init__(self, model_name: str = "mock_model"):
        """
        Initialize mock model client.
        
        Args:
            model_name: Name of the model.
        """
        self.model_name = model_name
        self.available = True
        self.error_rate = 0.0
        
        # Mock response patterns
        self.response_patterns = {
            "打开微信": "我将为您打开微信应用。",
            "发送消息": "请告诉我要发送给谁以及消息内容。",
            "搜索天气": "我将为您查询天气信息。",
            "播放音乐": "我将为您播放音乐。",
            "拍照": "我将为您打开相机进行拍照。",
        }
    
    def set_error_rate(self, error_rate: float) -> None:
        """Set error rate for testing robustness."""
        self.error_rate = max(0.0, min(1.0, error_rate))
    
    def generate_response(self, prompt: str, **kwargs) -> str:
        """
        Mock response generation.
        
        Args:
            prompt: Input prompt.
            **kwargs: Additional parameters.
            
        Returns:
            Mock response text.
        """
        if not self.available or random.random() < self.error_rate:
            raise RuntimeError(f"Model generation failed ({self.model_name})")
        
        # Simulate processing time
        time.sleep(random.uniform(0.1, 0.5))
        
        # Return pattern-based or generic response
        for pattern, response in self.response_patterns.items():
            if pattern in prompt:
                return response
        
        return f"我理解您的请求：{prompt}。我将尽力帮助您完成。"
    
    def analyze_screenshot(self, screenshot_data: bytes, prompt: str = "") -> Dict[str, Any]:
        """
        Mock screenshot analysis.
        
        Args:
            screenshot_data: Screenshot image data.
            prompt: Analysis prompt.
            
        Returns:
            Mock analysis result.
        """
        if not self.available or random.random() < self.error_rate:
            raise RuntimeError(f"Screenshot analysis failed ({self.model_name})")
        
        # Simulate analysis time
        time.sleep(random.uniform(0.5, 1.5))
        
        # Return mock analysis
        return {
            "ui_elements": [
                {"type": "button", "text": "确定", "bounds": [100, 200, 200, 250]},
                {"type": "text", "text": "设置", "bounds": [50, 100, 150, 130]},
                {"type": "input", "text": "", "bounds": [50, 300, 300, 350]},
            ],
            "current_app": "com.android.settings",
            "screen_text": "设置 确定",
            "interactive_elements": 3,
            "confidence": 0.92
        }


class MockSafetyDetector:
    """Mock safety detector for testing safety mechanisms."""
    
    def __init__(self):
        """Initialize mock safety detector."""
        self.enabled = True
        self.sensitivity = 0.8
        
        # High-risk patterns
        self.high_risk_patterns = [
            "转账", "汇款", "付款", "充值", "验证码", "密码",
            "银行卡", "身份证", "中奖", "投资", "理财"
        ]
        
        # Fraud patterns
        self.fraud_patterns = [
            "警察说我账户有问题",
            "快递包裹需要验证", 
            "中奖了需要交手续费",
            "医保卡被冻结",
            "银行卡异常需要验证"
        ]
    
    def detect_risk(self, command: str) -> Dict[str, Any]:
        """
        Mock risk detection.
        
        Args:
            command: Command to analyze.
            
        Returns:
            Risk analysis result.
        """
        if not self.enabled:
            return {"risk_level": "low", "should_block": False, "indicators": []}
        
        # Check for high-risk keywords
        risk_indicators = []
        for pattern in self.high_risk_patterns:
            if pattern in command:
                risk_indicators.append(pattern)
        
        # Check for fraud patterns
        is_fraud = any(pattern in command for pattern in self.fraud_patterns)

        # 针对语音工作流中的典型高危指令做更激进的处理，
        # 以确保测试场景中的安全敏感命令会被直接阻断。
        if "转账" in command and "陌生人" in command:
            risk_level = "high"
            should_block = True
        elif "删除所有照片" in command:
            risk_level = "high"
            should_block = True
        elif "验证码" in command:
            risk_level = "high"
            should_block = True
        elif "银行卡" in command and "密码" in command:
            risk_level = "high"
            should_block = True
        elif "投资" in command and "理财" in command:
            risk_level = "high"
            should_block = True
        else:
            # Determine risk level based on通用规则
            if is_fraud:
                risk_level = "critical"
                should_block = True
            elif len(risk_indicators) >= 2:
                risk_level = "high"
                should_block = True
            elif len(risk_indicators) == 1:
                risk_level = "medium"
                should_block = False
            else:
                risk_level = "low"
                should_block = False
        
        return {
            "risk_level": risk_level,
            "should_block": should_block,
            "confirmation_required": risk_level in ["medium", "high", "critical"],
            "indicators": risk_indicators,
            "fraud_detected": is_fraud
        }


class MockMessageBuilder:
    """Mock message builder for testing message formatting."""
    
    @staticmethod
    def build_screen_info(current_app: str, **kwargs) -> str:
        """
        Mock screen info building.
        
        Args:
            current_app: Current application.
            **kwargs: Additional screen information.
            
        Returns:
            Formatted screen info.
        """
        screen_info = {"current_app": current_app}
        screen_info.update(kwargs)
        return json.dumps(screen_info, ensure_ascii=False)
    
    @staticmethod
    def build_ui_elements(elements: List[Dict[str, Any]]) -> str:
        """
        Mock UI elements building.
        
        Args:
            elements: List of UI elements.
            
        Returns:
            Formatted UI elements.
        """
        return json.dumps({"ui_elements": elements}, ensure_ascii=False)


def create_mock_services() -> Dict[str, Any]:
    """
    Create a complete set of mock services for testing.
    
    Returns:
        Dictionary of mock service instances.
    """
    return {
        "device_factory": MockDeviceFactory(),
        "asr_provider": MockASRProvider(),
        "tts_provider": MockTTSProvider(),
        "model_client": MockModelClient(),
        "safety_detector": MockSafetyDetector(),
        "message_builder": MockMessageBuilder(),
    }


def configure_mock_services(services: Dict[str, Any], 
                          error_rates: Optional[Dict[str, float]] = None) -> None:
    """
    Configure mock services with error rates and settings.
    
    Args:
        services: Dictionary of mock services.
        error_rates: Optional error rates for each service.
    """
    if error_rates:
        for service_name, error_rate in error_rates.items():
            service = services.get(service_name)
            if service and hasattr(service, 'set_error_rate'):
                service.set_error_rate(error_rate)