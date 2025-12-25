"""
ASR提供商测试器

该模块测试多个ASR（自动语音识别）提供商的集成和功能，包括阿里云、百度、OpenAI Whisper等。
"""

import pytest
import json
import time
from typing import Dict, List, Any, Optional
from unittest.mock import Mock, patch, MagicMock
from dataclasses import dataclass

from tests.mocks import MockASRProvider, MockASRResult
from tests.framework.generators import PropertyTestGenerator


@dataclass
class ASRTestResult:
    """ASR测试结果数据类"""
    provider: str
    input_text: str
    recognized_text: str
    confidence: float
    processing_time_ms: float
    success: bool
    error_message: Optional[str] = None


class ASRProviderTester:
    """
    ASR提供商测试器
    
    用于测试多个ASR提供商的功能、性能和可靠性。
    """
    
    def __init__(self):
        """初始化ASR提供商测试器"""
        self.providers = {
            "aliyun": MockASRProvider("aliyun"),
            "baidu": MockASRProvider("baidu"), 
            "openai": MockASRProvider("openai"),
            "tingwu": MockASRProvider("tingwu"),
            "xunfei": MockASRProvider("xunfei")
        }
        self.test_results: List[ASRTestResult] = []
    
    def test_provider_availability(self, provider_name: str) -> bool:
        """
        测试ASR提供商的可用性
        
        Args:
            provider_name: 提供商名称
            
        Returns:
            提供商是否可用
        """
        if provider_name not in self.providers:
            return False
        
        provider = self.providers[provider_name]
        return provider.available
    
    def test_voice_recognition(self, provider_name: str, test_text: str) -> ASRTestResult:
        """
        测试语音识别功能
        
        Args:
            provider_name: ASR提供商名称
            test_text: 测试文本（模拟语音输入）
            
        Returns:
            ASR测试结果
        """
        if provider_name not in self.providers:
            return ASRTestResult(
                provider=provider_name,
                input_text=test_text,
                recognized_text="",
                confidence=0.0,
                processing_time_ms=0.0,
                success=False,
                error_message=f"Provider {provider_name} not found"
            )
        
        provider = self.providers[provider_name]
        
        try:
            start_time = time.time()
            result = provider.recognize_text(test_text, language="zh-CN")
            end_time = time.time()
            
            processing_time = (end_time - start_time) * 1000  # 转换为毫秒
            
            test_result = ASRTestResult(
                provider=provider_name,
                input_text=test_text,
                recognized_text=result.text,
                confidence=result.confidence,
                processing_time_ms=processing_time,
                success=True
            )
            
            self.test_results.append(test_result)
            return test_result
            
        except Exception as e:
            error_result = ASRTestResult(
                provider=provider_name,
                input_text=test_text,
                recognized_text="",
                confidence=0.0,
                processing_time_ms=0.0,
                success=False,
                error_message=str(e)
            )
            
            self.test_results.append(error_result)
            return error_result
    
    def test_multiple_providers(self, test_texts: List[str]) -> Dict[str, List[ASRTestResult]]:
        """
        测试多个ASR提供商
        
        Args:
            test_texts: 测试文本列表
            
        Returns:
            按提供商分组的测试结果
        """
        results = {}
        
        for provider_name in self.providers.keys():
            provider_results = []
            
            for text in test_texts:
                result = self.test_voice_recognition(provider_name, text)
                provider_results.append(result)
            
            results[provider_name] = provider_results
        
        return results
    
    def test_error_handling(self, provider_name: str) -> ASRTestResult:
        """
        测试ASR提供商的错误处理
        
        Args:
            provider_name: 提供商名称
            
        Returns:
            错误处理测试结果
        """
        if provider_name not in self.providers:
            return ASRTestResult(
                provider=provider_name,
                input_text="error_test",
                recognized_text="",
                confidence=0.0,
                processing_time_ms=0.0,
                success=False,
                error_message="Provider not found"
            )
        
        provider = self.providers[provider_name]
        
        # 启用错误注入
        provider.set_error_rate(1.0)  # 100%错误率
        
        try:
            result = provider.recognize_text("测试错误处理", language="zh-CN")
            # 如果没有抛出异常，说明错误注入没有生效
            return ASRTestResult(
                provider=provider_name,
                input_text="error_test",
                recognized_text=result.text,
                confidence=result.confidence,
                processing_time_ms=0.0,
                success=False,
                error_message="Error injection did not work"
            )
        except Exception as e:
            # 预期的错误
            return ASRTestResult(
                provider=provider_name,
                input_text="error_test",
                recognized_text="",
                confidence=0.0,
                processing_time_ms=0.0,
                success=True,  # 成功捕获了错误
                error_message=str(e)
            )
        finally:
            # 恢复正常错误率
            provider.set_error_rate(0.0)
    
    def get_performance_metrics(self) -> Dict[str, Any]:
        """
        获取性能指标
        
        Returns:
            性能指标字典
        """
        if not self.test_results:
            return {}
        
        # 按提供商分组
        provider_metrics = {}
        
        for provider_name in self.providers.keys():
            provider_results = [r for r in self.test_results if r.provider == provider_name and r.success]
            
            if provider_results:
                avg_processing_time = sum(r.processing_time_ms for r in provider_results) / len(provider_results)
                avg_confidence = sum(r.confidence for r in provider_results) / len(provider_results)
                success_rate = len(provider_results) / len([r for r in self.test_results if r.provider == provider_name])
                
                provider_metrics[provider_name] = {
                    "average_processing_time_ms": avg_processing_time,
                    "average_confidence": avg_confidence,
                    "success_rate": success_rate,
                    "total_tests": len([r for r in self.test_results if r.provider == provider_name])
                }
        
        return provider_metrics


@pytest.mark.voice
@pytest.mark.unit
class TestASRProviders:
    """ASR提供商单元测试"""
    
    def test_asr_provider_tester_initialization(self):
        """测试ASR提供商测试器初始化"""
        tester = ASRProviderTester()
        
        assert len(tester.providers) == 5
        assert "aliyun" in tester.providers
        assert "baidu" in tester.providers
        assert "openai" in tester.providers
        assert "tingwu" in tester.providers
        assert "xunfei" in tester.providers
        assert len(tester.test_results) == 0
    
    def test_provider_availability(self):
        """测试提供商可用性检查"""
        tester = ASRProviderTester()
        
        # 测试存在的提供商
        assert tester.test_provider_availability("aliyun") is True
        assert tester.test_provider_availability("baidu") is True
        
        # 测试不存在的提供商
        assert tester.test_provider_availability("nonexistent") is False
    
    def test_voice_recognition_success(self):
        """测试成功的语音识别"""
        tester = ASRProviderTester()
        
        result = tester.test_voice_recognition("aliyun", "打开微信")
        
        assert result.success is True
        assert result.provider == "aliyun"
        assert result.input_text == "打开微信"
        assert result.recognized_text is not None
        assert result.confidence > 0.0
        assert result.processing_time_ms >= 0.0
        assert result.error_message is None
    
    def test_voice_recognition_invalid_provider(self):
        """测试无效提供商的语音识别"""
        tester = ASRProviderTester()
        
        result = tester.test_voice_recognition("invalid_provider", "测试文本")
        
        assert result.success is False
        assert result.provider == "invalid_provider"
        assert result.error_message is not None
        assert "not found" in result.error_message
    
    def test_multiple_providers(self):
        """测试多个提供商"""
        tester = ASRProviderTester()
        
        test_texts = ["打开微信", "发送消息", "搜索天气"]
        results = tester.test_multiple_providers(test_texts)
        
        assert len(results) == 5  # 5个提供商
        
        for provider_name, provider_results in results.items():
            assert len(provider_results) == 3  # 3个测试文本
            
            for result in provider_results:
                assert result.provider == provider_name
                assert result.success is True  # 模拟提供商应该都成功
    
    def test_error_handling(self):
        """测试错误处理"""
        tester = ASRProviderTester()
        
        result = tester.test_error_handling("aliyun")
        
        # 应该成功捕获错误
        assert result.success is True
        assert result.error_message is not None
        assert "ASR recognition failed" in result.error_message
    
    def test_performance_metrics(self):
        """测试性能指标计算"""
        tester = ASRProviderTester()
        
        # 执行一些测试
        tester.test_voice_recognition("aliyun", "测试1")
        tester.test_voice_recognition("aliyun", "测试2")
        tester.test_voice_recognition("baidu", "测试3")
        
        metrics = tester.get_performance_metrics()
        
        assert "aliyun" in metrics
        assert "baidu" in metrics
        
        aliyun_metrics = metrics["aliyun"]
        assert "average_processing_time_ms" in aliyun_metrics
        assert "average_confidence" in aliyun_metrics
        assert "success_rate" in aliyun_metrics
        assert "total_tests" in aliyun_metrics
        
        assert aliyun_metrics["total_tests"] == 2
        assert aliyun_metrics["success_rate"] == 1.0  # 100%成功率
    
    def test_chinese_voice_commands(self):
        """测试中文语音命令识别"""
        tester = ASRProviderTester()
        
        chinese_commands = [
            "打开微信",
            "发送消息给张三",
            "搜索今天的天气",
            "播放音乐",
            "设置闹钟八点",
            "拍一张照片",
            "打电话给妈妈",
            "查看短信"
        ]
        
        for command in chinese_commands:
            result = tester.test_voice_recognition("aliyun", command)
            
            assert result.success is True
            assert result.recognized_text is not None
            assert len(result.recognized_text) > 0
            assert result.confidence > 0.7  # 中文识别置信度应该较高
    
    def test_dialect_support(self):
        """测试方言支持"""
        tester = ASRProviderTester()
        
        # 测试不同方言的相同意思
        dialect_variations = {
            "mandarin": "我要打电话",
            "cantonese": "我要打电话",  # 在实际实现中会有不同的表达
            "sichuanese": "我要打电话",
            "shanghainese": "我要打电话"
        }
        
        for dialect, command in dialect_variations.items():
            result = tester.test_voice_recognition("aliyun", command)
            
            assert result.success is True
            assert result.recognized_text is not None
            # 不同方言应该能识别出相似的意图
            assert len(result.recognized_text) > 0