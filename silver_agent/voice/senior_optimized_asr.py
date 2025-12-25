"""老年用户优化的ASR实现。"""

import logging
from typing import Any, Dict, List, Optional

logger = logging.getLogger(__name__)


class SeniorOptimizedASR:
    """
    老年用户优化的ASR。
    
    针对老年用户的特殊需求进行优化，包括：
    - 增加容错性
    - 降低语速要求
    - 增强噪音容忍度
    - 情感检测
    - 友好错误提示
    """
    
    def __init__(self, base_client: Any):
        """
        初始化老年用户优化器。
        
        Args:
            base_client: 基础ASR客户端（AliyunASR 或 AliyunNlsSDKClient，使用官方SDK）
        """
        self.base_client = base_client
        self.config = base_client.config
        
        # 优化参数
        self.optimized_config = self.optimize_parameters_for_seniors()
    
    def optimize_parameters_for_seniors(self) -> Dict[str, Any]:
        """
        针对老年用户优化参数。
        
        Returns:
            优化后的参数字典
        """
        return {
            "max_sentence_silence": getattr(self.config, 'senior_max_silence', 1200) or 1200,  # 1.2秒
            "noise_threshold": getattr(self.config, 'senior_noise_threshold', -20.0) or -20.0,  # dB
            "speech_rate_min": getattr(self.config, 'senior_speech_rate_min', 0.5) or 0.5,
            "enable_emotion_detection": getattr(self.config, 'enable_emotion_detection', True) or True,
            "patience_mode": True,  # 耐心模式
        }
    
    async def recognize_with_patience(
        self, 
        audio_data: bytes,
        max_attempts: int = 3
    ) -> Dict[str, Any]:
        """
        耐心识别模式。
        
        针对老年用户，提供多次尝试和友好的错误提示。
        
        Args:
            audio_data: 音频数据
            max_attempts: 最大尝试次数
            
        Returns:
            识别结果字典，包含：
            - text: 识别的文本
            - confidence: 置信度 (0-1)
            - emotion: 检测到的情感
            - suggestions: 改善建议列表
            - error: 错误信息（如果有）
        """
        result = {
            "text": "",
            "confidence": 0.0,
            "emotion": "neutral",
            "suggestions": [],
            "error": None,
        }
        
        for attempt in range(max_attempts):
            try:
                # 基础识别（使用官方SDK，transcribe方法是同步的）
                # 如果 base_client 是 ASREngine，使用 transcribe 方法
                if hasattr(self.base_client, 'transcribe'):
                    text = self.base_client.transcribe(audio_data)
                elif hasattr(self.base_client, 'recognize_stream'):
                    # 如果是异步方法，需要 await
                    import asyncio
                    if asyncio.iscoroutinefunction(self.base_client.recognize_stream):
                        text = await self.base_client.recognize_stream(audio_data)
                    else:
                        text = self.base_client.recognize_stream(audio_data)
                else:
                    raise ValueError("base_client 不支持识别方法")
                result["text"] = text
                
                # 置信度评估
                confidence = self._calculate_confidence(audio_data, text)
                result["confidence"] = confidence
                
                # 情感检测
                emotion = self.detect_confusion_in_speech(audio_data, text)
                result["emotion"] = emotion
                
                # 如果置信度低，提供建议
                if confidence < 0.7:
                    quality_assessment = self._assess_audio_quality(audio_data)
                    result["suggestions"] = self.generate_helpful_suggestions(
                        quality_assessment, confidence
                    )
                else:
                    # 高置信度，清除之前的建议
                    result["suggestions"] = []
                
                # 如果识别成功，返回结果
                if text and confidence > 0.5:
                    return result
                    
            except Exception as e:
                logger.warning(f"识别尝试 {attempt + 1} 失败: {e}")
                result["error"] = str(e)
                
                # 最后一次尝试失败，生成友好建议
                if attempt == max_attempts - 1:
                    result["suggestions"] = [
                        "请重新说一遍",
                        "请说得慢一些",
                        "请靠近麦克风",
                        "请到安静的地方",
                    ]
        
        return result
    
    def _calculate_confidence(self, audio_data: bytes, text: str) -> float:
        """
        计算识别置信度。
        
        Args:
            audio_data: 音频数据
            text: 识别的文本
            
        Returns:
            置信度 (0-1)
        """
        # 简化的置信度计算
        # 实际应该基于ASR服务返回的置信度分数
        
        confidence = 0.8  # 默认置信度
        
        # 如果文本为空，置信度为0
        if not text or not text.strip():
            return 0.0
        
        # 如果文本太短，降低置信度
        if len(text.strip()) < 2:
            confidence = 0.5
        
        # 如果文本包含很多标点符号或特殊字符，可能识别不准确
        special_chars = len([c for c in text if not c.isalnum() and c not in "，。！？"])
        if special_chars > len(text) * 0.3:
            confidence *= 0.8
        
        # 音频质量影响置信度
        quality = self._assess_audio_quality(audio_data)
        if quality["quality"] == "poor":
            confidence *= 0.7
        elif quality["quality"] == "fair":
            confidence *= 0.9
        
        return min(confidence, 1.0)
    
    def _assess_audio_quality(self, audio_data: bytes) -> Dict[str, Any]:
        """
        评估音频质量。
        
        Args:
            audio_data: 音频数据
            
        Returns:
            质量评估结果
        """
        try:
            from silver_agent.voice.audio_preprocessor import AudioPreprocessor
            preprocessor = AudioPreprocessor(self.config)
            return preprocessor.assess_audio_quality(audio_data)
        except Exception as e:
            logger.error(f"音频质量评估错误: {e}")
            return {
                "snr": 0.0,
                "volume": 0.0,
                "quality": "unknown",
                "suggestions": []
            }
    
    def detect_confusion_in_speech(
        self, 
        audio_data: bytes, 
        text: str
    ) -> str:
        """
        检测语音中的困惑情绪。
        
        Args:
            audio_data: 音频数据
            text: 识别的文本
            
        Returns:
            检测到的情感: "neutral", "confused", "anxious"
        """
        # 简化的情感检测
        # 实际应该使用音频特征和文本特征进行更复杂的分析
        
        confusion_keywords = [
            "那个", "这个", "嗯", "啊", "呃", "就是", "怎么说",
            "不知道", "不明白", "不懂", "不会"
        ]
        
        text_lower = text.lower()
        
        # 检查困惑关键词
        confusion_count = sum(1 for keyword in confusion_keywords if keyword in text_lower)
        
        if confusion_count >= 3:
            return "confused"
        elif confusion_count >= 1:
            return "anxious"
        else:
            return "neutral"
    
    def generate_helpful_suggestions(
        self, 
        quality_assessment: Dict[str, Any],
        confidence: float
    ) -> List[str]:
        """
        生成改善建议。
        
        Args:
            quality_assessment: 音频质量评估结果
            confidence: 识别置信度
            
        Returns:
            建议列表
        """
        suggestions = []
        
        # 基于音频质量的建议
        if quality_assessment.get("quality") == "poor":
            suggestions.extend(quality_assessment.get("suggestions", []))
        
        # 基于置信度的建议
        if confidence < 0.5:
            suggestions.append("请重新说一遍，说得更清楚一些")
        elif confidence < 0.7:
            suggestions.append("请说得慢一些，确保每个字都清晰")
        
        # 通用建议
        if not suggestions:
            suggestions.append("请确保在安静的环境中说话")
            suggestions.append("请靠近麦克风说话")
        
        return suggestions[:3]  # 最多返回3条建议
    
    async def recognize_with_quality_check(
        self, 
        audio_data: bytes
    ) -> Dict[str, Any]:
        """
        带质量检查的语音识别。
        
        Args:
            audio_data: 音频数据
            
        Returns:
            识别结果字典
        """
        # 先评估音频质量
        quality = self._assess_audio_quality(audio_data)
        
        # 如果质量太差，直接返回建议
        if quality["quality"] == "poor" and quality.get("snr", 0) < 5:
            return {
                "text": "",
                "confidence": 0.0,
                "emotion": "neutral",
                "suggestions": quality.get("suggestions", []),
                "error": "音频质量太差，无法识别",
            }
        
        # 进行识别
        return await self.recognize_with_patience(audio_data)

