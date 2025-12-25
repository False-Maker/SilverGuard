"""ASR错误处理和重试机制实现。"""

import asyncio
import logging
import time
from typing import Any, Callable, Dict, Optional
from collections import defaultdict

try:
    from silver_agent.voice.alibaba_asr_client import (
        AlibabaASRException,
    )
    # 使用AlibabaASRException作为基础异常类（官方SDK客户端也使用这个异常类）
    ASRException = AlibabaASRException
    
    # 创建具体的异常类（基于错误消息判断）
    class ASRConnectionException(AlibabaASRException):
        """ASR连接异常"""
        pass
    
    class ASRAuthenticationException(AlibabaASRException):
        """ASR认证异常"""
        pass
    
except ImportError:
    # 如果没有alibaba_asr_client，创建基类
    class ASRException(Exception):
        """ASR基础异常类"""
        pass
    
    class ASRConnectionException(ASRException):
        """ASR连接异常"""
        pass
    
    class ASRAuthenticationException(ASRException):
        """ASR认证异常"""
        pass

logger = logging.getLogger(__name__)


class RetryStrategy:
    """
    智能重试策略。
    
    实现指数退避重试机制，支持：
    - 根据错误类型调整重试次数
    - 动态调整退避时间
    - 记录重试历史用于分析
    """
    
    def __init__(self, config: Any):
        """
        初始化重试策略。
        
        Args:
            config: ASRConfig配置对象
        """
        self.config = config
        self.base_max_retries = getattr(config, 'max_retries', 3) or 3
        self.base_retry_backoff = getattr(config, 'retry_backoff', 2.0) or 2.0
        
        # 根据错误类型的重试次数配置
        self.error_type_retries = {
            'connection': 5,      # 连接错误：最多重试5次
            'timeout': 4,         # 超时错误：最多重试4次
            'network': 4,         # 网络错误：最多重试4次
            'asr_service': 3,     # ASR服务错误：最多重试3次
            'authentication': 0,  # 认证错误：不重试
            'invalid_input': 0,   # 无效输入：不重试
            'unknown': 2,         # 未知错误：最多重试2次
        }
        
        # 重试历史记录（用于分析）
        self.retry_history: list[Dict[str, Any]] = []
        self.max_history_size = 100  # 最多保留100条历史记录
        
        # 动态退避调整
        self.dynamic_backoff_multiplier = 1.0  # 动态调整因子
        self.success_count = 0  # 连续成功次数
        self.failure_count = 0  # 连续失败次数
    
    async def execute_with_retry(
        self,
        func: Callable,
        *args,
        **kwargs
    ) -> Any:
        """
        带智能重试的执行。
        
        Args:
            func: 要执行的函数
            *args: 位置参数
            **kwargs: 关键字参数
            
        Returns:
            函数执行结果
            
        Raises:
            Exception: 如果所有重试都失败
        """
        last_exception = None
        error_type = 'unknown'
        
        # 先分类错误类型以确定最大重试次数
        if len(args) > 0 or 'error' in kwargs:
            try:
                # 尝试执行一次以获取错误类型
                return await func(*args, **kwargs)
            except Exception as e:
                last_exception = e
                error_type = self._classify_error_type(e)
        
        max_retries = self.get_max_retries_for_error(error_type)
        
        for attempt in range(max_retries):
            try:
                result = await func(*args, **kwargs)
                # 成功：更新动态退避和记录
                self.update_dynamic_backoff(True)
                self.record_retry(error_type, attempt, True, 0.0)
                return result
            except Exception as e:
                last_exception = e
                error_type = self._classify_error_type(e)
                
                # 判断是否应该重试
                if not self.should_retry(e, attempt):
                    self.update_dynamic_backoff(False)
                    self.record_retry(error_type, attempt, False, 0.0)
                    raise
                
                # 计算动态退避延迟
                delay = self.calculate_backoff_delay(attempt, error_type)
                
                logger.warning(
                    f"执行失败 (尝试 {attempt + 1}/{max_retries}, 错误类型: {error_type}): {e}, "
                    f"{delay:.2f}秒后重试"
                )
                
                await asyncio.sleep(delay)
        
        # 所有重试都失败
        self.update_dynamic_backoff(False)
        self.record_retry(error_type, max_retries - 1, False, 0.0)
        raise last_exception
    
    def _classify_error_type(self, error: Exception) -> str:
        """
        分类错误类型（内部方法）。
        
        Args:
            error: 异常对象
            
        Returns:
            错误类型字符串
        """
        if isinstance(error, ASRAuthenticationException):
            return 'authentication'
        elif isinstance(error, ASRConnectionException):
            return 'connection'
        elif isinstance(error, ASRException):
            error_msg = str(error).lower()
            if 'timeout' in error_msg or '超时' in error_msg:
                return 'timeout'
            elif 'network' in error_msg or '网络' in error_msg:
                return 'network'
            else:
                return 'asr_service'
        elif isinstance(error, TimeoutError):
            return 'timeout'
        elif isinstance(error, ValueError):
            return 'invalid_input'
        else:
            error_msg = str(error).lower()
            if 'connection' in error_msg or '连接' in error_msg:
                return 'connection'
            elif 'timeout' in error_msg or '超时' in error_msg:
                return 'timeout'
            elif 'network' in error_msg or '网络' in error_msg:
                return 'network'
            return 'unknown'
    
    def get_max_retries_for_error(self, error_type: str) -> int:
        """
        根据错误类型获取最大重试次数。
        
        Args:
            error_type: 错误类型
            
        Returns:
            最大重试次数
        """
        return self.error_type_retries.get(error_type, self.base_max_retries)
    
    def calculate_backoff_delay(self, attempt: int, error_type: str = 'unknown') -> float:
        """
        计算退避延迟（动态调整）。
        
        Args:
            attempt: 当前尝试次数（从0开始）
            error_type: 错误类型，用于调整延迟
            
        Returns:
            延迟时间（秒）
        """
        # 基础延迟
        base_delay = self.base_retry_backoff ** attempt
        
        # 根据错误类型调整
        error_adjustments = {
            'connection': 1.5,    # 连接错误：增加50%延迟
            'timeout': 1.3,       # 超时错误：增加30%延迟
            'network': 1.2,       # 网络错误：增加20%延迟
            'asr_service': 1.0,   # 服务错误：不调整
        }
        adjustment = error_adjustments.get(error_type, 1.0)
        
        # 应用动态调整因子
        delay = base_delay * adjustment * self.dynamic_backoff_multiplier
        
        # 限制最大延迟（30秒）
        return min(delay, 30.0)
    
    def update_dynamic_backoff(self, success: bool) -> None:
        """
        根据成功/失败情况动态调整退避因子。
        
        Args:
            success: 是否成功
        """
        if success:
            self.success_count += 1
            self.failure_count = 0
            # 成功时降低退避因子（更快重试）
            if self.success_count >= 3:
                self.dynamic_backoff_multiplier = max(0.7, self.dynamic_backoff_multiplier * 0.95)
                self.success_count = 0
        else:
            self.failure_count += 1
            self.success_count = 0
            # 失败时提高退避因子（更慢重试）
            if self.failure_count >= 3:
                self.dynamic_backoff_multiplier = min(2.0, self.dynamic_backoff_multiplier * 1.1)
                self.failure_count = 0
    
    def record_retry(self, error_type: str, attempt: int, success: bool, delay: float) -> None:
        """
        记录重试历史。
        
        Args:
            error_type: 错误类型
            attempt: 尝试次数
            success: 是否成功
            delay: 延迟时间
        """
        record = {
            'error_type': error_type,
            'attempt': attempt,
            'success': success,
            'delay': delay,
            'timestamp': time.time() if 'time' in globals() else None,
        }
        
        self.retry_history.append(record)
        
        # 限制历史记录大小
        if len(self.retry_history) > self.max_history_size:
            self.retry_history.pop(0)
    
    def get_retry_statistics(self) -> Dict[str, Any]:
        """
        获取重试统计信息。
        
        Returns:
            统计信息字典
        """
        if not self.retry_history:
            return {
                'total_retries': 0,
                'success_rate': 0.0,
                'avg_attempts': 0.0,
                'error_type_distribution': {},
            }
        
        total_retries = len(self.retry_history)
        successful_retries = sum(1 for r in self.retry_history if r['success'])
        success_rate = successful_retries / total_retries if total_retries > 0 else 0.0
        
        # 错误类型分布
        error_types = {}
        for record in self.retry_history:
            error_type = record['error_type']
            error_types[error_type] = error_types.get(error_type, 0) + 1
        
        # 平均尝试次数
        avg_attempts = sum(r['attempt'] + 1 for r in self.retry_history) / total_retries
        
        return {
            'total_retries': total_retries,
            'success_rate': success_rate,
            'avg_attempts': avg_attempts,
            'error_type_distribution': error_types,
            'dynamic_backoff_multiplier': self.dynamic_backoff_multiplier,
        }
    
    def should_retry(self, error: Exception, attempt: int) -> bool:
        """
        判断是否应该重试。
        
        Args:
            error: 发生的异常
            attempt: 当前尝试次数
            
        Returns:
            是否应该重试
        """
        # 如果已达到最大重试次数，不再重试
        if attempt >= self.max_retries - 1:
            return False
        
        error_msg = str(error).lower()
        
        # 认证错误通常不应该重试
        if isinstance(error, ASRAuthenticationException) or "auth" in error_msg or "认证" in error_msg:
            return False
        
        # 连接错误应该重试
        if isinstance(error, ASRConnectionException):
            return True
        
        # 其他ASR错误可以重试
        if isinstance(error, ASRException):
            # 检查是否是认证错误（通过错误消息）
            if "auth" in error_msg or "认证" in error_msg:
                return False
            return True
        
        # 网络相关错误应该重试
        if any(keyword in error_msg for keyword in [
            "connection", "timeout", "network", "网络", "连接", "超时"
        ]):
            return True
        
        # 默认不重试
        return False


class ASRErrorHandler:
    """
    ASR错误处理器（增强版）。
    
    提供统一的错误处理和用户友好的错误消息。
    支持错误趋势分析和自动故障恢复。
    """
    
    def __init__(self, config: Any):
        """
        初始化错误处理器。
        
        Args:
            config: ASRConfig配置对象
        """
        self.config = config
        self.retry_strategy = RetryStrategy(config)
        
        # 错误历史记录（用于趋势分析）
        self.error_history: list[Dict[str, Any]] = []
        self.max_history_size = 200  # 最多保留200条错误记录
        
        # 错误趋势分析
        self.error_trends = defaultdict(int)  # 错误类型计数
        self.time_window = 300  # 分析时间窗口（5分钟）
    
    async def handle_error(
        self,
        error: Exception,
        context: Optional[Dict[str, Any]] = None
    ) -> str:
        """
        统一错误处理。
        
        Args:
            error: 发生的异常
            context: 错误上下文信息
            
        Returns:
            用户友好的错误消息
        """
        error_type = self.classify_error(error)
        user_message = self.generate_user_friendly_message(error_type, error)
        
        logger.error(
            f"ASR错误 [{error_type}]: {error}",
            extra={"context": context} if context else {}
        )
        
        return user_message
    
    def classify_error(self, error: Exception) -> str:
        """
        详细错误分类。
        
        Args:
            error: 发生的异常
            
        Returns:
            错误类型字符串
        """
        error_type = self._detailed_classify(error)
        
        # 记录错误历史
        self._record_error(error_type, error)
        
        return error_type
    
    def _detailed_classify(self, error: Exception) -> str:
        """
        详细错误分类（内部方法）。
        
        Args:
            error: 发生的异常
            
        Returns:
            错误类型字符串
        """
        error_msg = str(error).lower()
        
        if isinstance(error, ASRAuthenticationException):
            return "authentication"
        elif isinstance(error, ASRConnectionException):
            return "connection"
        elif isinstance(error, ASRException):
            # 细分 ASR 服务错误
            if 'timeout' in error_msg or '超时' in error_msg:
                return "asr_timeout"
            elif 'too_many_requests' in error_msg or '请求过多' in error_msg:
                return "asr_rate_limit"
            elif 'invalid' in error_msg or '无效' in error_msg:
                return "asr_invalid"
            else:
                return "asr_service"
        elif isinstance(error, TimeoutError):
            return "timeout"
        elif isinstance(error, ValueError):
            if 'empty' in error_msg or '空' in error_msg:
                return "empty_input"
            else:
                return "invalid_input"
        elif isinstance(error, ConnectionError):
            return "connection"
        elif isinstance(error, OSError):
            if 'network' in error_msg or '网络' in error_msg:
                return "network_error"
            else:
                return "os_error"
        else:
            # 根据错误消息进一步分类
            if 'network' in error_msg or '网络' in error_msg:
                return "network_error"
            elif 'connection' in error_msg or '连接' in error_msg:
                return "connection"
            elif 'timeout' in error_msg or '超时' in error_msg:
                return "timeout"
            elif 'auth' in error_msg or '认证' in error_msg:
                return "authentication"
            else:
                return "unknown"
    
    def _record_error(self, error_type: str, error: Exception) -> None:
        """
        记录错误历史。
        
        Args:
            error_type: 错误类型
            error: 异常对象
        """
        record = {
            'error_type': error_type,
            'error_msg': str(error),
            'timestamp': time.time(),
            'error_class': error.__class__.__name__,
        }
        
        self.error_history.append(record)
        self.error_trends[error_type] += 1
        
        # 限制历史记录大小
        if len(self.error_history) > self.max_history_size:
            old_record = self.error_history.pop(0)
            self.error_trends[old_record['error_type']] -= 1
            if self.error_trends[old_record['error_type']] <= 0:
                del self.error_trends[old_record['error_type']]
        
        # 清理过期记录
        current_time = time.time()
        self.error_history = [
            r for r in self.error_history 
            if current_time - r['timestamp'] < self.time_window
        ]
    
    def analyze_error_trends(self) -> Dict[str, Any]:
        """
        分析错误趋势。
        
        Returns:
            趋势分析结果
        """
        if not self.error_history:
            return {
                'total_errors': 0,
                'error_rate': 0.0,
                'most_common_errors': [],
                'trend': 'stable',
                'suggestions': [],
            }
        
        current_time = time.time()
        recent_errors = [
            r for r in self.error_history 
            if current_time - r['timestamp'] < self.time_window
        ]
        
        total_errors = len(recent_errors)
        
        # 错误频率（每分钟）
        error_rate = total_errors / (self.time_window / 60)
        
        # 最常见的错误类型
        error_counts = defaultdict(int)
        for record in recent_errors:
            error_counts[record['error_type']] += 1
        
        most_common = sorted(
            error_counts.items(), 
            key=lambda x: x[1], 
            reverse=True
        )[:5]
        
        # 趋势判断
        if total_errors == 0:
            trend = 'stable'
        elif len(recent_errors) > len(self.error_history) * 0.7:
            trend = 'increasing'
        elif len(recent_errors) < len(self.error_history) * 0.3:
            trend = 'decreasing'
        else:
            trend = 'stable'
        
        # 生成建议
        suggestions = self._generate_suggestions(error_counts, trend)
        
        return {
            'total_errors': total_errors,
            'error_rate': error_rate,
            'most_common_errors': most_common,
            'trend': trend,
            'suggestions': suggestions,
            'time_window_minutes': self.time_window / 60,
        }
    
    def _generate_suggestions(self, error_counts: Dict[str, int], trend: str) -> list[str]:
        """
        根据错误统计生成改进建议。
        
        Args:
            error_counts: 错误类型计数
            trend: 错误趋势
            
        Returns:
            建议列表
        """
        suggestions = []
        
        # 根据错误类型给出建议
        if error_counts.get('connection', 0) > 5:
            suggestions.append("检测到大量连接错误，请检查网络连接稳定性")
        
        if error_counts.get('asr_rate_limit', 0) > 2:
            suggestions.append("ASR请求频率过高，建议增加请求间隔或使用请求队列")
        
        if error_counts.get('timeout', 0) > 3:
            suggestions.append("频繁出现超时，建议检查网络延迟或增加超时时间")
        
        if error_counts.get('authentication', 0) > 0:
            suggestions.append("检测到认证错误，请检查ASR配置和凭证")
        
        if trend == 'increasing':
            suggestions.append("错误频率正在上升，建议检查系统状态和网络连接")
        
        if not suggestions:
            suggestions.append("错误趋势正常，系统运行稳定")
        
        return suggestions
    
    def should_auto_recover(self) -> bool:
        """
        判断是否应该自动恢复。
        
        Returns:
            是否应该尝试自动恢复
        """
        trends = self.analyze_error_trends()
        
        # 如果错误率很低或趋势稳定，可以尝试恢复
        if trends['error_rate'] < 0.5 and trends['trend'] != 'increasing':
            return True
        
        return False
    
    def generate_user_friendly_message(
        self,
        error_type: str,
        error: Exception
    ) -> str:
        """
        生成用户友好的错误消息。
        
        Args:
            error_type: 错误类型
            error: 异常对象
            
        Returns:
            用户友好的错误消息
        """
        error_message = str(error)
        
        # 错误消息映射
        friendly_messages = {
            "authentication": "抱歉，认证失败，请检查配置信息。",
            "connection": "抱歉，网络连接出现问题，请检查网络后重试。",
            "asr_service": "抱歉，语音识别服务暂时不可用，请稍后再试。",
            "timeout": "抱歉，识别超时，请重新说话。",
            "invalid_input": "抱歉，没有识别到语音内容，请重新说话。",
            "unknown": "抱歉，语音识别遇到问题，请稍后再试。",
        }
        
        # 检查错误消息中的关键词
        if "网络" in error_message or "network" in error_message.lower():
            return friendly_messages["connection"]
        if "超时" in error_message or "timeout" in error_message.lower():
            return friendly_messages["timeout"]
        if "空" in error_message or "empty" in error_message.lower():
            return friendly_messages["invalid_input"]
        if "认证" in error_message or "auth" in error_message.lower():
            return friendly_messages["authentication"]
        
        return friendly_messages.get(error_type, friendly_messages["unknown"])


class FallbackManager:
    """
    降级管理器（增强版）。
    
    当ASR服务不可用时，提供降级方案。
    支持多种降级策略：
    - 降级到文本输入
    - 降级到离线模式（本地Whisper）
    - 切换到备用ASR提供商
    - 降级状态持久化
    """
    
    def __init__(self, voice_interface: Any, config: Any = None):
        """
        初始化降级管理器。
        
        Args:
            voice_interface: SilverVoiceInterface实例
            config: ASRConfig配置对象（可选）
        """
        self.voice_interface = voice_interface
        self.config = config
        self.fallback_count = 0
        self.max_fallback_attempts = getattr(config, 'max_fallback_attempts', 3) if config else 3
        
        # 备用ASR提供商列表（按优先级排序）
        self.fallback_providers = getattr(config, 'fallback_providers', ['aliyun', 'tingwu', 'whisper']) if config else ['aliyun', 'tingwu', 'whisper']
        self.current_provider = getattr(config, 'provider', 'aliyun') if config else 'aliyun'
        self.current_fallback_index = 0
        
        # 降级状态
        self.fallback_state = {
            'mode': 'normal',  # normal, text_input, offline, alternative_provider
            'reason': '',
            'timestamp': None,
            'provider': None,
        }
        
        # 离线模式引擎（本地Whisper）
        self.offline_engine = None
        self._init_offline_engine()
        
        # 降级历史记录
        self.fallback_history: list[Dict[str, Any]] = []
        self.max_history_size = 50
    
    async def fallback_to_text_input(self, reason: str) -> str:
        """
        降级到文本输入。
        
        Args:
            reason: 降级原因
            
        Returns:
            提示消息
        """
        self.fallback_count += 1
        logger.info(f"降级到文本输入模式 (第 {self.fallback_count} 次): {reason}")
        
        self.fallback_state['mode'] = 'text_input'
        self.fallback_state['reason'] = reason
        self.fallback_state['timestamp'] = time.time()
        
        self._record_fallback('text_input', reason)
        self.notify_fallback("text_input", reason)
        
        message = "语音识别暂时不可用，请使用文字输入"
        if self.fallback_count >= self.max_fallback_attempts:
            message += f"\n提示：已连续失败 {self.fallback_count} 次，建议检查网络连接或ASR配置"
        
        return message
    
    async def fallback_to_offline_mode(self, reason: str = "") -> str:
        """
        降级到离线模式（完整实现）。
        
        Args:
            reason: 降级原因
            
        Returns:
            提示消息
        """
        logger.info(f"降级到离线模式: {reason}")
        
        if not self.offline_engine:
            return "离线模式不可用：本地Whisper引擎未安装或初始化失败"
        
        self.fallback_state['mode'] = 'offline'
        self.fallback_state['reason'] = reason or "网络连接不稳定"
        self.fallback_state['timestamp'] = time.time()
        self.fallback_state['provider'] = 'whisper'
        
        self._record_fallback('offline', reason)
        self.notify_fallback("offline", reason)
        
        return "网络连接不稳定，已切换到离线模式（本地Whisper）。识别速度可能较慢"
    
    def _init_offline_engine(self) -> None:
        """初始化离线模式引擎（本地Whisper）"""
        try:
            from silver_agent.voice.asr_engine import get_asr_engine
            
            # 创建临时配置用于离线引擎
            if self.config:
                import copy
                offline_config = copy.deepcopy(self.config)
                offline_config.provider = "whisper"
                self.offline_engine = get_asr_engine(offline_config)
                if self.offline_engine and self.offline_engine.is_available():
                    logger.info("离线ASR引擎（Whisper）初始化成功")
                else:
                    self.offline_engine = None
                    logger.warning("离线ASR引擎不可用，离线模式将受限")
        except Exception as e:
            logger.debug(f"离线ASR引擎初始化失败: {e}，离线模式不可用")
            self.offline_engine = None
    
    async def fallback_to_alternative_provider(self, current_provider: str) -> str:
        """
        切换到备用ASR提供商（实际实现）。
        
        Args:
            current_provider: 当前ASR提供商
            
        Returns:
            提示消息
        """
        logger.info(f"尝试切换到备用ASR提供商 (当前: {current_provider})")
        
        try:
            # 在当前提供商列表中查找下一个可用提供商
            if current_provider.lower() not in [p.lower() for p in self.fallback_providers]:
                # 如果当前提供商不在列表中，从第一个开始
                self.current_fallback_index = 0
            else:
                # 找到下一个提供商
                current_index = next(
                    i for i, p in enumerate(self.fallback_providers) 
                    if p.lower() == current_provider.lower()
                )
                self.current_fallback_index = (current_index + 1) % len(self.fallback_providers)
            
            next_provider = self.fallback_providers[self.current_fallback_index]
            
            # 尝试切换提供商
            if self._switch_provider(next_provider):
                self.fallback_state['mode'] = 'alternative_provider'
                self.fallback_state['provider'] = next_provider
                self.fallback_state['reason'] = f"从 {current_provider} 切换到 {next_provider}"
                self.fallback_state['timestamp'] = time.time()
                
                self._record_fallback('alternative_provider', self.fallback_state['reason'])
                self.notify_fallback("alternative_provider", self.fallback_state['reason'])
                
                return f"已切换到备用ASR提供商: {next_provider}"
            else:
                # 切换失败，尝试下一个
                if self.current_fallback_index < len(self.fallback_providers) - 1:
                    self.current_fallback_index += 1
                    return await self.fallback_to_alternative_provider(current_provider)
                else:
                    return "没有可用的备用ASR提供商"
        except Exception as e:
            logger.error(f"切换ASR提供商失败: {e}")
            return "切换备用提供商失败"
    
    def _switch_provider(self, provider: str) -> bool:
        """
        切换到指定的ASR提供商。
        
        Args:
            provider: 提供商名称
            
        Returns:
            是否切换成功
        """
        try:
            if not self.config:
                return False
            
            # 更新配置
            original_provider = self.config.provider
            self.config.provider = provider
            
            # 尝试重新初始化ASR引擎
            try:
                from silver_agent.voice.asr_engine import get_asr_engine
                test_engine = get_asr_engine(self.config)
                if test_engine and test_engine.is_available():
                    self.current_provider = provider
                    logger.info(f"成功切换到ASR提供商: {provider}")
                    return True
                else:
                    # 恢复原配置
                    self.config.provider = original_provider
                    logger.warning(f"ASR提供商 {provider} 不可用")
                    return False
            except Exception as e:
                # 恢复原配置
                self.config.provider = original_provider
                logger.warning(f"切换ASR提供商失败: {e}")
                return False
        except Exception as e:
            logger.error(f"切换提供商时出错: {e}")
            return False
    
    async def recognize_with_offline_mode(self, audio_data: bytes) -> str:
        """
        使用离线模式进行语音识别。
        
        Args:
            audio_data: 音频数据
            
        Returns:
            识别结果文本
            
        Raises:
            RuntimeError: 当离线引擎不可用时
        """
        if not self.offline_engine:
            raise RuntimeError("离线ASR引擎不可用")
        
        try:
            return self.offline_engine.transcribe(audio_data)
        except Exception as e:
            logger.error(f"离线模式识别失败: {e}")
            raise RuntimeError(f"离线模式识别失败: {e}") from e
    
    def notify_fallback(self, fallback_type: str, reason: str) -> None:
        """
        通知降级事件。
        
        Args:
            fallback_type: 降级类型
            reason: 降级原因
        """
        logger.warning(f"降级事件: {fallback_type} - {reason}")
    
    def reset_fallback_count(self) -> None:
        """重置降级计数器"""
        self.fallback_count = 0
    
    def should_attempt_fallback(self) -> bool:
        """
        判断是否应该尝试降级。
        
        Returns:
            是否应该降级
        """
        return self.fallback_count < self.max_fallback_attempts
    
    def _record_fallback(self, fallback_type: str, reason: str) -> None:
        """
        记录降级历史。
        
        Args:
            fallback_type: 降级类型
            reason: 降级原因
        """
        record = {
            'type': fallback_type,
            'reason': reason,
            'timestamp': time.time(),
            'provider': self.fallback_state.get('provider'),
        }
        
        self.fallback_history.append(record)
        if len(self.fallback_history) > self.max_history_size:
            self.fallback_history.pop(0)
    
    def get_fallback_state(self) -> Dict[str, Any]:
        """
        获取当前降级状态。
        
        Returns:
            降级状态字典
        """
        return self.fallback_state.copy()
    
    def save_fallback_state(self, filepath: str = ".fallback_state.json") -> None:
        """
        保存降级状态到文件（持久化）。
        
        Args:
            filepath: 保存路径
        """
        try:
            import json
            state = {
                'fallback_state': self.fallback_state,
                'fallback_count': self.fallback_count,
                'current_provider': self.current_provider,
                'current_fallback_index': self.current_fallback_index,
            }
            with open(filepath, 'w', encoding='utf-8') as f:
                json.dump(state, f, indent=2, ensure_ascii=False)
            logger.debug(f"降级状态已保存到: {filepath}")
        except Exception as e:
            logger.warning(f"保存降级状态失败: {e}")
    
    def load_fallback_state(self, filepath: str = ".fallback_state.json") -> bool:
        """
        从文件加载降级状态（持久化恢复）。
        
        Args:
            filepath: 文件路径
            
        Returns:
            是否加载成功
        """
        try:
            import json
            import os
            
            if not os.path.exists(filepath):
                return False
            
            with open(filepath, 'r', encoding='utf-8') as f:
                state = json.load(f)
            
            self.fallback_state = state.get('fallback_state', self.fallback_state)
            self.fallback_count = state.get('fallback_count', 0)
            self.current_provider = state.get('current_provider', self.current_provider)
            self.current_fallback_index = state.get('current_fallback_index', 0)
            
            logger.info(f"降级状态已从 {filepath} 加载")
            return True
        except Exception as e:
            logger.warning(f"加载降级状态失败: {e}")
            return False
    
    def get_fallback_statistics(self) -> Dict[str, Any]:
        """
        获取降级统计信息。
        
        Returns:
            统计信息字典
        """
        if not self.fallback_history:
            return {
                'total_fallbacks': 0,
                'current_mode': self.fallback_state['mode'],
                'fallback_distribution': {},
            }
        
        # 统计各类型降级次数
        type_counts = defaultdict(int)
        for record in self.fallback_history:
            type_counts[record['type']] += 1
        
        return {
            'total_fallbacks': len(self.fallback_history),
            'current_mode': self.fallback_state['mode'],
            'fallback_distribution': dict(type_counts),
            'fallback_count': self.fallback_count,
            'current_provider': self.current_provider,
            'offline_engine_available': self.offline_engine is not None,
        }

