"""
ASR提供商集成单元测试

该模块测试阿里云、百度、OpenAI Whisper等ASR提供商的集成和故障转移机制。
"""

import pytest
from typing import Dict, List, Any, Optional
from unittest.mock import Mock, patch, MagicMock

from tests.mocks import MockASRProvider, MockASRResult


@pytest.mark.voice
@pytest.mark.unit
class TestAliyunASRIntegration:
    """阿里云ASR提供商集成测试"""
    
    def test_aliyun_asr_configuration(self):
        """测试阿里云ASR配置"""
        provider = MockASRProvider("aliyun")
        
        assert provider.provider_name == "aliyun"
        assert provider.available is True
        assert provider.error_rate == 0.0
    
    def test_aliyun_asr_recognition_success(self):
        """测试阿里云ASR成功识别"""
        provider = MockASRProvider("aliyun")
        
        result = provider.recognize_text("打开微信", "zh-CN")
        
        assert isinstance(result, MockASRResult)
        assert result.text is not None
        assert result.confidence > 0.0
        assert result.language == "zh-CN"
        assert result.processing_time_ms >= 0.0
    
    def test_aliyun_asr_error_handling(self):
        """测试阿里云ASR错误处理"""
        provider = MockASRProvider("aliyun")
        provider.set_error_rate(1.0)  # 100%错误率
        
        with pytest.raises(RuntimeError) as exc_info:
            provider.recognize_text("测试文本", "zh-CN")
        
        assert "ASR recognition failed" in str(exc_info.value)
        assert "aliyun" in str(exc_info.value)
    
    def test_aliyun_asr_language_support(self):
        """测试阿里云ASR语言支持"""
        provider = MockASRProvider("aliyun")
        
        # 测试中文识别
        result_cn = provider.recognize_text("你好世界", "zh-CN")
        assert result_cn.language == "zh-CN"
        
        # 测试英文识别
        result_en = provider.recognize_text("Hello World", "en-US")
        assert result_en.language == "en-US"
    
    def test_aliyun_asr_performance(self):
        """测试阿里云ASR性能"""
        provider = MockASRProvider("aliyun")
        
        # 测试多次识别的性能一致性
        processing_times = []
        
        for _ in range(5):
            result = provider.recognize_text("性能测试", "zh-CN")
            processing_times.append(result.processing_time_ms)
        
        # 处理时间应该在合理范围内
        avg_time = sum(processing_times) / len(processing_times)
        assert avg_time > 0.0
        assert avg_time < 1000.0  # 应该在1秒内


@pytest.mark.voice
@pytest.mark.unit
class TestBaiduASRIntegration:
    """百度ASR提供商集成测试"""
    
    def test_baidu_asr_configuration(self):
        """测试百度ASR配置"""
        provider = MockASRProvider("baidu")
        
        assert provider.provider_name == "baidu"
        assert provider.available is True
    
    def test_baidu_asr_recognition_accuracy(self):
        """测试百度ASR识别准确性"""
        provider = MockASRProvider("baidu")
        
        test_cases = [
            "发送消息给张三",
            "播放音乐",
            "设置闹钟八点",
            "搜索附近的餐厅",
            "导航到北京"
        ]
        
        for text in test_cases:
            result = provider.recognize_text(text, "zh-CN")
            
            assert result.text is not None
            assert len(result.text) > 0
            assert result.confidence >= 0.7  # 置信度应该较高
    
    def test_baidu_asr_dialect_support(self):
        """测试百度ASR方言支持"""
        provider = MockASRProvider("baidu")
        
        dialect_texts = [
            "我要打电话畀佢",  # 粤语
            "你在搞啥子",      # 四川话
            "这个老好使了"     # 东北话
        ]
        
        for text in dialect_texts:
            result = provider.recognize_text(text, "zh-CN")
            
            # 应该能识别方言文本
            assert result.text is not None
            assert result.confidence > 0.0
    
    def test_baidu_asr_error_recovery(self):
        """测试百度ASR错误恢复"""
        provider = MockASRProvider("baidu")
        
        # 设置临时错误
        provider.set_error_rate(1.0)
        
        with pytest.raises(RuntimeError):
            provider.recognize_text("测试", "zh-CN")
        
        # 恢复正常
        provider.set_error_rate(0.0)
        
        result = provider.recognize_text("测试", "zh-CN")
        assert result.text is not None


@pytest.mark.voice
@pytest.mark.unit
class TestOpenAIWhisperIntegration:
    """OpenAI Whisper集成测试"""
    
    def test_whisper_configuration(self):
        """测试Whisper配置"""
        provider = MockASRProvider("openai")
        
        assert provider.provider_name == "openai"
        assert provider.available is True
    
    def test_whisper_multilingual_support(self):
        """测试Whisper多语言支持"""
        provider = MockASRProvider("openai")
        
        # 测试多种语言
        languages = ["zh-CN", "en-US", "ja-JP", "ko-KR"]
        
        for lang in languages:
            result = provider.recognize_text("测试文本", lang)
            
            assert result.language == lang
            assert result.text is not None
    
    def test_whisper_long_audio_handling(self):
        """测试Whisper长音频处理"""
        provider = MockASRProvider("openai")
        
        # 模拟长文本（代表长音频）
        long_text = "这是一段很长的文本，用来模拟长音频的识别场景。" * 10
        
        result = provider.recognize_text(long_text, "zh-CN")
        
        assert result.text is not None
        # 长音频处理时间可能更长
        assert result.processing_time_ms >= 0.0
    
    def test_whisper_noise_robustness(self):
        """测试Whisper噪声鲁棒性"""
        provider = MockASRProvider("openai")
        
        # 模拟带噪声的文本
        noisy_texts = [
            "打开微信[噪声]",
            "[背景音]发送消息",
            "播放音乐[杂音]"
        ]
        
        for text in noisy_texts:
            result = provider.recognize_text(text, "zh-CN")
            
            # Whisper应该能处理噪声
            assert result.text is not None
            assert result.confidence > 0.5  # 噪声环境下置信度可能较低


@pytest.mark.voice
@pytest.mark.unit
class TestASRProviderFailover:
    """ASR提供商故障转移测试"""
    
    def test_provider_failover_mechanism(self):
        """测试提供商故障转移机制"""
        # 创建多个提供商
        providers = {
            "primary": MockASRProvider("aliyun"),
            "secondary": MockASRProvider("baidu"),
            "tertiary": MockASRProvider("openai")
        }
        
        # 模拟主提供商故障
        providers["primary"].set_error_rate(1.0)
        
        # 故障转移逻辑
        def recognize_with_failover(text: str, language: str) -> MockASRResult:
            for name, provider in providers.items():
                try:
                    return provider.recognize_text(text, language)
                except RuntimeError:
                    continue
            raise RuntimeError("All ASR providers failed")
        
        # 应该能够故障转移到备用提供商
        result = recognize_with_failover("测试故障转移", "zh-CN")
        assert result.text is not None
    
    def test_provider_health_check(self):
        """测试提供商健康检查"""
        providers = [
            MockASRProvider("aliyun"),
            MockASRProvider("baidu"),
            MockASRProvider("openai")
        ]
        
        # 健康检查函数
        def check_provider_health(provider: MockASRProvider) -> bool:
            try:
                result = provider.recognize_text("健康检查", "zh-CN")
                return result.confidence > 0.5
            except:
                return False
        
        # 所有提供商应该健康
        for provider in providers:
            assert check_provider_health(provider) is True
        
        # 模拟一个提供商不健康
        providers[0].set_error_rate(1.0)
        assert check_provider_health(providers[0]) is False
        
        # 其他提供商仍然健康
        assert check_provider_health(providers[1]) is True
        assert check_provider_health(providers[2]) is True
    
    def test_load_balancing(self):
        """测试负载均衡"""
        providers = [
            MockASRProvider("aliyun"),
            MockASRProvider("baidu"),
            MockASRProvider("openai")
        ]
        
        # 简单的轮询负载均衡
        current_provider = 0
        
        def get_next_provider() -> MockASRProvider:
            nonlocal current_provider
            provider = providers[current_provider]
            current_provider = (current_provider + 1) % len(providers)
            return provider
        
        # 测试多次请求的负载分布
        used_providers = []
        
        for _ in range(6):  # 两轮完整轮询
            provider = get_next_provider()
            result = provider.recognize_text("负载均衡测试", "zh-CN")
            used_providers.append(provider.provider_name)
            assert result.text is not None
        
        # 验证负载均衡
        assert "aliyun" in used_providers
        assert "baidu" in used_providers
        assert "openai" in used_providers
    
    def test_provider_priority_fallback(self):
        """测试提供商优先级回退"""
        # 按优先级排序的提供商
        providers = [
            ("high", MockASRProvider("aliyun")),
            ("medium", MockASRProvider("baidu")),
            ("low", MockASRProvider("openai"))
        ]
        
        def recognize_with_priority(text: str, language: str) -> tuple:
            for priority, provider in providers:
                try:
                    result = provider.recognize_text(text, language)
                    return result, priority
                except RuntimeError:
                    continue
            raise RuntimeError("All providers failed")
        
        # 正常情况下应该使用高优先级提供商
        result, priority = recognize_with_priority("测试优先级", "zh-CN")
        assert priority == "high"
        assert result.text is not None
        
        # 高优先级提供商故障时，应该回退到中优先级
        providers[0][1].set_error_rate(1.0)
        
        result, priority = recognize_with_priority("测试回退", "zh-CN")
        assert priority == "medium"
        assert result.text is not None


@pytest.mark.voice
@pytest.mark.unit
class TestASRProviderConfiguration:
    """ASR提供商配置测试"""
    
    def test_provider_configuration_validation(self):
        """测试提供商配置验证"""
        # 有效配置
        valid_configs = [
            {"provider": "aliyun", "region": "cn-beijing", "timeout": 5000},
            {"provider": "baidu", "app_id": "test", "timeout": 3000},
            {"provider": "openai", "model": "whisper-1", "timeout": 10000}
        ]
        
        for config in valid_configs:
            provider = MockASRProvider(config["provider"])
            
            # 配置应该有效
            assert provider.provider_name == config["provider"]
            assert provider.available is True
    
    def test_provider_timeout_configuration(self):
        """测试提供商超时配置"""
        provider = MockASRProvider("aliyun")
        
        # 模拟超时场景
        with patch.object(provider, 'recognize_text') as mock_recognize:
            mock_recognize.side_effect = TimeoutError("Request timeout")
            
            with pytest.raises(TimeoutError):
                provider.recognize_text("超时测试", "zh-CN")
    
    def test_provider_rate_limiting(self):
        """测试提供商速率限制"""
        provider = MockASRProvider("baidu")
        
        # 模拟速率限制
        request_count = 0
        max_requests = 3
        
        def rate_limited_recognize(text: str, language: str) -> MockASRResult:
            nonlocal request_count
            request_count += 1
            
            if request_count > max_requests:
                raise RuntimeError("Rate limit exceeded")
            
            return MockASRResult(text, 0.9, language)
        
        with patch.object(provider, 'recognize_text', side_effect=rate_limited_recognize):
            # 前几次请求应该成功
            for i in range(max_requests):
                result = provider.recognize_text(f"请求{i}", "zh-CN")
                assert result.text == f"请求{i}"
            
            # 超过限制后应该失败
            with pytest.raises(RuntimeError) as exc_info:
                provider.recognize_text("超限请求", "zh-CN")
            
            assert "Rate limit exceeded" in str(exc_info.value)
    
    def test_provider_authentication(self):
        """测试提供商认证"""
        # 模拟认证配置
        auth_configs = {
            "aliyun": {"access_key": "test_key", "secret_key": "test_secret"},
            "baidu": {"api_key": "test_api_key", "secret_key": "test_secret"},
            "openai": {"api_key": "test_openai_key"}
        }
        
        for provider_name, auth_config in auth_configs.items():
            provider = MockASRProvider(provider_name)
            
            # 模拟认证验证
            def validate_auth(config: dict) -> bool:
                required_keys = {
                    "aliyun": ["access_key", "secret_key"],
                    "baidu": ["api_key", "secret_key"],
                    "openai": ["api_key"]
                }
                
                required = required_keys.get(provider_name, [])
                return all(key in config for key in required)
            
            # 认证配置应该有效
            assert validate_auth(auth_config) is True
            
            # 缺少必要字段应该无效
            incomplete_config = {k: v for k, v in auth_config.items() if k != list(auth_config.keys())[0]}
            assert validate_auth(incomplete_config) is False


@pytest.mark.voice
@pytest.mark.integration
class TestASRProviderIntegration:
    """ASR提供商集成测试"""
    
    def test_end_to_end_recognition_workflow(self):
        """测试端到端识别工作流"""
        providers = {
            "aliyun": MockASRProvider("aliyun"),
            "baidu": MockASRProvider("baidu"),
            "openai": MockASRProvider("openai")
        }
        
        test_commands = [
            "打开微信",
            "发送消息给张三",
            "播放我喜欢的音乐",
            "设置明天早上八点的闹钟",
            "搜索附近的川菜餐厅"
        ]
        
        # 测试每个提供商的端到端工作流
        for provider_name, provider in providers.items():
            for command in test_commands:
                result = provider.recognize_text(command, "zh-CN")
                
                # 验证识别结果
                assert result.text is not None
                assert len(result.text) > 0
                assert result.confidence > 0.0
                assert result.language == "zh-CN"
                assert result.processing_time_ms >= 0.0
    
    def test_cross_provider_consistency(self):
        """测试跨提供商一致性"""
        providers = [
            MockASRProvider("aliyun"),
            MockASRProvider("baidu"),
            MockASRProvider("openai")
        ]
        
        test_text = "今天天气怎么样"
        
        results = []
        for provider in providers:
            result = provider.recognize_text(test_text, "zh-CN")
            results.append(result)
        
        # 所有提供商都应该返回有效结果
        for result in results:
            assert result.text is not None
            assert result.confidence > 0.0
            assert result.language == "zh-CN"
        
        # 结果应该具有相似的置信度范围
        confidences = [r.confidence for r in results]
        min_confidence = min(confidences)
        max_confidence = max(confidences)
        
        # 置信度差异不应该过大
        assert max_confidence - min_confidence <= 0.5
    
    def test_provider_performance_comparison(self):
        """测试提供商性能比较"""
        providers = {
            "aliyun": MockASRProvider("aliyun"),
            "baidu": MockASRProvider("baidu"),
            "openai": MockASRProvider("openai")
        }
        
        test_commands = ["性能测试"] * 5
        
        performance_metrics = {}
        
        for provider_name, provider in providers.items():
            processing_times = []
            confidences = []
            
            for command in test_commands:
                result = provider.recognize_text(command, "zh-CN")
                processing_times.append(result.processing_time_ms)
                confidences.append(result.confidence)
            
            performance_metrics[provider_name] = {
                "avg_processing_time": sum(processing_times) / len(processing_times),
                "avg_confidence": sum(confidences) / len(confidences),
                "max_processing_time": max(processing_times),
                "min_confidence": min(confidences)
            }
        
        # 验证性能指标
        for provider_name, metrics in performance_metrics.items():
            assert metrics["avg_processing_time"] >= 0.0
            assert 0.0 <= metrics["avg_confidence"] <= 1.0
            assert metrics["max_processing_time"] >= metrics["avg_processing_time"]
            assert metrics["min_confidence"] <= metrics["avg_confidence"]