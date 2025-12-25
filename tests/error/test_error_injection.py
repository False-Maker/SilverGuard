"""
错误注入测试框架

**Feature: comprehensive-testing**
**Validates: Requirements 7.5**

该模块提供错误注入测试框架，用于测试系统在各种错误情况下的行为。
"""

import pytest
import random
from typing import Dict, Any, List, Callable, Optional
from unittest.mock import Mock, patch
from enum import Enum

from silver_agent.intent_adapter import IntentAdapter
from phone_agent.model.client import ModelConfig


class ErrorType(Enum):
    """错误类型枚举"""
    NETWORK_TIMEOUT = "network_timeout"
    NETWORK_CONNECTION_ERROR = "network_connection_error"
    API_ERROR = "api_error"
    INVALID_RESPONSE = "invalid_response"
    DEVICE_ERROR = "device_error"
    TIMEOUT_ERROR = "timeout_error"
    JSON_DECODE_ERROR = "json_decode_error"
    VALUE_ERROR = "value_error"


class ErrorInjector:
    """
    错误注入器
    
    用于在测试中注入各种类型的错误，验证系统的错误处理能力。
    """
    
    def __init__(self):
        """初始化错误注入器"""
        self.error_rate = 0.0
        self.error_types: List[ErrorType] = []
        self.injection_count = 0
    
    def set_error_rate(self, rate: float) -> None:
        """
        设置错误率
        
        Args:
            rate: 错误率 (0.0-1.0)
        """
        self.error_rate = max(0.0, min(1.0, rate))
    
    def add_error_type(self, error_type: ErrorType) -> None:
        """
        添加错误类型
        
        Args:
            error_type: 错误类型
        """
        if error_type not in self.error_types:
            self.error_types.append(error_type)
    
    def should_inject_error(self) -> bool:
        """
        判断是否应该注入错误
        
        Returns:
            是否应该注入错误
        """
        if not self.error_types:
            return False
        return random.random() < self.error_rate
    
    def inject_error(self, error_type: Optional[ErrorType] = None) -> Exception:
        """
        注入错误
        
        Args:
            error_type: 错误类型，如果为None则随机选择
            
        Returns:
            错误异常
        """
        if not error_type:
            error_type = random.choice(self.error_types) if self.error_types else ErrorType.VALUE_ERROR
        
        self.injection_count += 1
        
        error_map = {
            ErrorType.NETWORK_TIMEOUT: TimeoutError("Network request timeout"),
            ErrorType.NETWORK_CONNECTION_ERROR: ConnectionError("Network connection failed"),
            ErrorType.API_ERROR: RuntimeError("API request failed"),
            ErrorType.INVALID_RESPONSE: ValueError("Invalid API response"),
            ErrorType.DEVICE_ERROR: RuntimeError("Device communication error"),
            ErrorType.TIMEOUT_ERROR: TimeoutError("Operation timeout"),
            ErrorType.JSON_DECODE_ERROR: json.JSONDecodeError("Expecting value", "", 0),
            ErrorType.VALUE_ERROR: ValueError("Invalid value")
        }
        
        return error_map.get(error_type, ValueError("Unknown error"))


class RecoveryScenarioTester:
    """
    恢复场景测试器
    
    测试系统在各种错误场景下的恢复能力。
    """
    
    def __init__(self):
        """初始化恢复场景测试器"""
        self.scenarios: List[Dict[str, Any]] = []
    
    def add_scenario(self, name: str, error_type: ErrorType, 
                    recovery_expected: bool, max_attempts: int = 3) -> None:
        """
        添加恢复场景
        
        Args:
            name: 场景名称
            error_type: 错误类型
            recovery_expected: 是否期望恢复
            max_attempts: 最大尝试次数
        """
        self.scenarios.append({
            "name": name,
            "error_type": error_type,
            "recovery_expected": recovery_expected,
            "max_attempts": max_attempts
        })
    
    def test_recovery(self, scenario_name: str, operation: Callable) -> Dict[str, Any]:
        """
        测试恢复场景
        
        Args:
            scenario_name: 场景名称
            operation: 要测试的操作
            
        Returns:
            测试结果
        """
        scenario = next((s for s in self.scenarios if s["name"] == scenario_name), None)
        if not scenario:
            return {"success": False, "error": "Scenario not found"}
        
        attempts = 0
        last_error = None
        
        while attempts < scenario["max_attempts"]:
            try:
                result = operation()
                return {
                    "success": True,
                    "recovered": True,
                    "attempts": attempts + 1,
                    "result": result
                }
            except Exception as e:
                last_error = e
                attempts += 1
        
        return {
            "success": scenario["recovery_expected"] is False,
            "recovered": False,
            "attempts": attempts,
            "error": str(last_error)
        }


class NetworkFailureSimulator:
    """
    网络故障模拟器
    
    模拟各种网络故障场景。
    """
    
    def __init__(self):
        """初始化网络故障模拟器"""
        self.failure_rate = 0.0
        self.latency_ms = 0
        self.packet_loss_rate = 0.0
    
    def set_failure_rate(self, rate: float) -> None:
        """
        设置故障率
        
        Args:
            rate: 故障率 (0.0-1.0)
        """
        self.failure_rate = max(0.0, min(1.0, rate))
    
    def set_latency(self, latency_ms: int) -> None:
        """
        设置延迟
        
        Args:
            latency_ms: 延迟毫秒数
        """
        self.latency_ms = max(0, latency_ms)
    
    def set_packet_loss(self, rate: float) -> None:
        """
        设置丢包率
        
        Args:
            rate: 丢包率 (0.0-1.0)
        """
        self.packet_loss_rate = max(0.0, min(1.0, rate))
    
    def simulate_network_operation(self, operation: Callable) -> Any:
        """
        模拟网络操作
        
        Args:
            operation: 要执行的操作
            
        Returns:
            操作结果
        """
        # 模拟延迟
        if self.latency_ms > 0:
            import time
            time.sleep(self.latency_ms / 1000.0)
        
        # 模拟丢包
        if random.random() < self.packet_loss_rate:
            raise ConnectionError("Packet loss simulated")
        
        # 模拟故障
        if random.random() < self.failure_rate:
            raise ConnectionError("Network failure simulated")
        
        return operation()


@pytest.mark.unit
@pytest.mark.error
class TestErrorInjectionFramework:
    """测试错误注入框架"""
    
    def test_error_injector_initialization(self):
        """测试错误注入器初始化"""
        injector = ErrorInjector()
        assert injector.error_rate == 0.0
        assert injector.error_types == []
        assert injector.injection_count == 0
    
    def test_error_injector_set_error_rate(self):
        """测试设置错误率"""
        injector = ErrorInjector()
        injector.set_error_rate(0.5)
        assert injector.error_rate == 0.5
        
        # 测试边界值
        injector.set_error_rate(1.5)  # 应该限制为1.0
        assert injector.error_rate == 1.0
        
        injector.set_error_rate(-0.5)  # 应该限制为0.0
        assert injector.error_rate == 0.0
    
    def test_error_injector_add_error_type(self):
        """测试添加错误类型"""
        injector = ErrorInjector()
        injector.add_error_type(ErrorType.NETWORK_TIMEOUT)
        assert ErrorType.NETWORK_TIMEOUT in injector.error_types
        
        injector.add_error_type(ErrorType.API_ERROR)
        assert len(injector.error_types) == 2
    
    def test_error_injector_inject_error(self):
        """测试注入错误"""
        injector = ErrorInjector()
        injector.add_error_type(ErrorType.NETWORK_TIMEOUT)
        
        error = injector.inject_error(ErrorType.NETWORK_TIMEOUT)
        assert isinstance(error, TimeoutError)
        assert injector.injection_count == 1


@pytest.mark.unit
@pytest.mark.error
class TestRecoveryScenarioTester:
    """测试恢复场景测试器"""
    
    def test_recovery_scenario_tester_initialization(self):
        """测试恢复场景测试器初始化"""
        tester = RecoveryScenarioTester()
        assert tester.scenarios == []
    
    def test_add_recovery_scenario(self):
        """测试添加恢复场景"""
        tester = RecoveryScenarioTester()
        tester.add_scenario("network_timeout", ErrorType.NETWORK_TIMEOUT, True, 3)
        
        assert len(tester.scenarios) == 1
        assert tester.scenarios[0]["name"] == "network_timeout"
        assert tester.scenarios[0]["recovery_expected"] is True


@pytest.mark.unit
@pytest.mark.error
class TestNetworkFailureSimulator:
    """测试网络故障模拟器"""
    
    def test_network_simulator_initialization(self):
        """测试网络模拟器初始化"""
        simulator = NetworkFailureSimulator()
        assert simulator.failure_rate == 0.0
        assert simulator.latency_ms == 0
        assert simulator.packet_loss_rate == 0.0
    
    def test_set_failure_rate(self):
        """测试设置故障率"""
        simulator = NetworkFailureSimulator()
        simulator.set_failure_rate(0.3)
        assert simulator.failure_rate == 0.3
    
    def test_set_latency(self):
        """测试设置延迟"""
        simulator = NetworkFailureSimulator()
        simulator.set_latency(100)
        assert simulator.latency_ms == 100
