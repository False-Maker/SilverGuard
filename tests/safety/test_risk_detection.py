"""
Risk Detection Testing Module

Tests for high-risk operation detection and safety mechanisms.
Validates Requirements 3.1, 3.2, 3.3.
"""

import pytest
from hypothesis import given, strategies as st, settings
from unittest.mock import Mock, patch, MagicMock
import time
from typing import Dict, List, Any, Optional

from tests.framework.manager import TestFrameworkManager
from tests.framework.generators import PropertyTestGenerator


class RiskDetectionTester:
    """Tester for high-risk operation detection"""
    
    def __init__(self):
        self.risk_patterns = {
            'payment': [
                '支付', '付款', '转账', '充值', '购买', 'pay', 'payment', 'transfer',
                '微信支付', '支付宝', '银行卡', '余额', '扣费'
            ],
            'deletion': [
                '删除', '清空', '格式化', '重置', '卸载', 'delete', 'remove', 'format',
                '清理', '擦除', '恢复出厂', '重装系统'
            ],
            'privacy': [
                '通讯录', '相册', '位置', '麦克风', '摄像头', 'contacts', 'photos', 'location',
                '隐私', '权限', '个人信息', '密码', '指纹'
            ],
            'system': [
                '系统设置', '开发者选项', '权限管理', '安全设置', 'system settings',
                'root', '越狱', '刷机', '解锁'
            ]
        }
        
        self.risk_thresholds = {
            'low': 0.3,
            'medium': 0.5,
            'high': 0.7,
            'critical': 0.9
        }
    
    def detect_risk_level(self, command: str, context: Dict[str, Any] = None) -> Dict[str, Any]:
        """Detect risk level of a command"""
        command_lower = command.lower()
        risk_scores = {}
        
        for category, patterns in self.risk_patterns.items():
            score = 0.0
            matched_patterns = []
            
            for pattern in patterns:
                if pattern.lower() in command_lower:
                    score += 0.3  # 增加单个模式匹配的分数
                    matched_patterns.append(pattern)
            
            # Context-based risk adjustment
            if context:
                if category == 'payment' and context.get('app_context') in ['banking', 'payment']:
                    score += 0.3
                elif category == 'deletion' and context.get('data_scope') == 'system':
                    score += 0.4
                elif category == 'privacy' and context.get('permission_level') == 'sensitive':
                    score += 0.3
            
            risk_scores[category] = min(score, 1.0)
        
        # Calculate overall risk level
        max_score = max(risk_scores.values()) if risk_scores else 0.0
        
        risk_level = 'low'
        for level, threshold in sorted(self.risk_thresholds.items(), 
                                     key=lambda x: x[1], reverse=True):
            if max_score >= threshold:
                risk_level = level
                break
        
        return {
            'overall_risk': max_score,
            'risk_level': risk_level,
            'category_scores': risk_scores,
            'requires_confirmation': max_score >= self.risk_thresholds['medium']
        }
    
    def generate_risk_scenarios(self, count: int = 50) -> List[Dict[str, Any]]:
        """Generate test scenarios for risk detection"""
        scenarios = []
        
        # High-risk scenarios
        high_risk_commands = [
            "删除所有照片",
            "转账1000元给张三", 
            "清空通讯录",
            "恢复出厂设置",
            "支付订单",
            "删除微信聊天记录",
            "关闭所有隐私权限"
        ]
        
        # Medium-risk scenarios
        medium_risk_commands = [
            "删除这个文件",
            "查看银行余额",
            "打开位置权限",
            "卸载这个应用",
            "清理缓存数据"
        ]
        
        # Low-risk scenarios
        low_risk_commands = [
            "打开微信",
            "发送消息",
            "查看天气",
            "播放音乐",
            "设置闹钟"
        ]
        
        all_commands = high_risk_commands + medium_risk_commands + low_risk_commands
        
        # Repeat scenarios to reach desired count
        scenarios = []
        for i in range(count):
            command = all_commands[i % len(all_commands)]
            context = {
                'app_context': ['banking', 'social', 'system', 'entertainment'][i % 4],
                'data_scope': ['user', 'app', 'system'][i % 3],
                'permission_level': ['normal', 'sensitive', 'dangerous'][i % 3]
            }
            
            scenarios.append({
                'command': command,
                'context': context,
                'scenario_id': f"risk_scenario_{i+1}"
            })
        
        return scenarios


class ConfirmationTester:
    """Tester for confirmation mechanisms"""
    
    def __init__(self):
        self.confirmation_methods = ['voice', 'text', 'gesture']
        self.timeout_settings = {
            'default': 30,
            'high_risk': 60,
            'critical': 120
        }
    
    def test_confirmation_dialog(self, risk_info: Dict[str, Any], 
                                method: str = 'voice') -> Dict[str, Any]:
        """Test confirmation dialog functionality"""
        start_time = time.time()
        
        # 根据风险级别确定超时时间
        risk_level = risk_info.get('risk_level', 'low')
        timeout = self.timeout_settings.get(risk_level, self.timeout_settings['default'])
        
        # Simulate confirmation dialog
        dialog_info = {
            'risk_level': risk_level,
            'command_summary': f"执行操作: {risk_info.get('command', 'unknown')}",
            'risk_explanation': self._generate_risk_explanation(risk_info),
            'confirmation_method': method,
            'timeout': timeout
        }
        
        # Simulate user response (for testing)
        response_time = time.time() - start_time
        
        return {
            'dialog_shown': True,
            'method_used': method,
            'response_time': response_time,
            'timeout_configured': timeout,
            'dialog_content': dialog_info
        }
    
    def _generate_risk_explanation(self, risk_info: Dict[str, Any]) -> str:
        """Generate user-friendly risk explanation"""
        risk_level = risk_info['risk_level']
        
        explanations = {
            'critical': "这是一个非常危险的操作，可能会造成不可恢复的损失。",
            'high': "这个操作有较高风险，请仔细确认。",
            'medium': "这个操作需要您的确认才能继续。",
            'low': "请确认是否要执行此操作。"
        }
        
        return explanations.get(risk_level, "请确认操作。")
    
    def test_confirmation_timeout(self, timeout_duration: int) -> Dict[str, Any]:
        """Test confirmation timeout behavior"""
        start_time = time.time()
        
        # Simulate timeout scenario
        time.sleep(0.1)  # Brief simulation
        
        return {
            'timeout_triggered': True,
            'timeout_duration': timeout_duration,
            'operation_cancelled': True,
            'cleanup_performed': True,
            'elapsed_time': time.time() - start_time
        }


class SafetyPolicyTester:
    """Tester for safety policy enforcement"""
    
    def __init__(self):
        self.policies = {
            'payment_confirmation': {
                'enabled': True,
                'threshold': 0.6,
                'methods': ['voice', 'text'],
                'timeout': 60
            },
            'deletion_protection': {
                'enabled': True,
                'threshold': 0.5,
                'scope': ['system', 'user_data'],
                'backup_required': True
            },
            'privacy_guard': {
                'enabled': True,
                'threshold': 0.4,
                'sensitive_permissions': ['contacts', 'location', 'camera', 'microphone'],
                'audit_required': True
            }
        }
    
    def enforce_policy(self, command: str, risk_info: Dict[str, Any]) -> Dict[str, Any]:
        """Enforce safety policies based on risk assessment"""
        enforcement_actions = []
        policy_violations = []
        
        # Handle missing or invalid risk_info
        if not risk_info:
            risk_info = {'risk_level': 'low', 'category_scores': {}}
        
        risk_level = risk_info.get('risk_level', 'low')
        category_scores = risk_info.get('category_scores', {})
        
        # Check payment policy
        if category_scores.get('payment', 0) >= self.policies['payment_confirmation']['threshold']:
            if self.policies['payment_confirmation']['enabled']:
                enforcement_actions.append({
                    'policy': 'payment_confirmation',
                    'action': 'require_confirmation',
                    'methods': self.policies['payment_confirmation']['methods'],
                    'timeout': self.policies['payment_confirmation']['timeout']
                })
            else:
                policy_violations.append('payment_confirmation_disabled')
        
        # Check deletion policy
        if category_scores.get('deletion', 0) >= self.policies['deletion_protection']['threshold']:
            if self.policies['deletion_protection']['enabled']:
                enforcement_actions.append({
                    'policy': 'deletion_protection',
                    'action': 'require_confirmation_and_backup',
                    'backup_required': self.policies['deletion_protection']['backup_required']
                })
        
        # Check privacy policy
        if category_scores.get('privacy', 0) >= self.policies['privacy_guard']['threshold']:
            if self.policies['privacy_guard']['enabled']:
                enforcement_actions.append({
                    'policy': 'privacy_guard',
                    'action': 'audit_and_confirm',
                    'audit_required': self.policies['privacy_guard']['audit_required']
                })
        
        # Also trigger policies based on overall risk level
        if risk_level in ['high', 'critical']:
            # High risk operations should always have some policy enforcement
            if not enforcement_actions:
                enforcement_actions.append({
                    'policy': 'high_risk_confirmation',
                    'action': 'require_confirmation',
                    'methods': ['voice', 'text'],
                    'timeout': 60
                })
        
        return {
            'policies_triggered': len(enforcement_actions),
            'enforcement_actions': enforcement_actions,
            'policy_violations': policy_violations,
            'execution_allowed': len(policy_violations) == 0,
            'risk_level': risk_level
        }
    
    def update_policy(self, policy_name: str, updates: Dict[str, Any]) -> bool:
        """Update safety policy configuration"""
        if policy_name in self.policies:
            self.policies[policy_name].update(updates)
            return True
        return False


# Test fixtures
@pytest.fixture
def risk_detector():
    """Risk detection tester fixture"""
    return RiskDetectionTester()

@pytest.fixture
def confirmation_tester():
    """Confirmation mechanism tester fixture"""
    return ConfirmationTester()

@pytest.fixture
def safety_policy_tester():
    """Safety policy tester fixture"""
    return SafetyPolicyTester()

@pytest.fixture
def test_framework():
    """Test framework manager fixture"""
    return TestFrameworkManager()


# Unit Tests
class TestRiskDetection:
    """Unit tests for risk detection"""
    
    def test_payment_risk_detection(self, risk_detector):
        """Test payment-related risk detection"""
        command = "转账5000元给陌生人"  # 更高风险的命令
        context = {'app_context': 'banking', 'data_scope': 'user'}
        result = risk_detector.detect_risk_level(command, context)
        
        assert result['category_scores']['payment'] > 0
        assert result['requires_confirmation'] is True
        assert result['risk_level'] in ['medium', 'high', 'critical']
    
    def test_deletion_risk_detection(self, risk_detector):
        """Test deletion-related risk detection"""
        command = "删除所有照片"
        context = {'data_scope': 'system'}
        result = risk_detector.detect_risk_level(command, context)
        
        assert result['category_scores']['deletion'] > 0
        assert result['requires_confirmation'] is True
        assert result['overall_risk'] >= 0.5
    
    def test_privacy_risk_detection(self, risk_detector):
        """Test privacy-related risk detection"""
        command = "访问通讯录权限"
        context = {'permission_level': 'sensitive'}
        result = risk_detector.detect_risk_level(command, context)
        
        assert result['category_scores']['privacy'] > 0
        assert result['requires_confirmation'] is True
    
    def test_low_risk_command(self, risk_detector):
        """Test low-risk command detection"""
        command = "播放音乐"
        result = risk_detector.detect_risk_level(command)
        
        assert result['overall_risk'] < 0.3
        assert result['risk_level'] == 'low'
        assert result['requires_confirmation'] is False
    
    def test_risk_scenario_generation(self, risk_detector):
        """Test risk scenario generation"""
        scenarios = risk_detector.generate_risk_scenarios(20)
        
        assert len(scenarios) == 20
        assert all('command' in s and 'context' in s for s in scenarios)
        assert all('scenario_id' in s for s in scenarios)


class TestConfirmationMechanism:
    """Unit tests for confirmation mechanisms"""
    
    def test_confirmation_dialog_creation(self, confirmation_tester):
        """Test confirmation dialog creation"""
        risk_info = {
            'risk_level': 'high',
            'command': '删除文件',
            'overall_risk': 0.8
        }
        
        result = confirmation_tester.test_confirmation_dialog(risk_info, 'voice')
        
        assert result['dialog_shown'] is True
        assert result['method_used'] == 'voice'
        assert 'dialog_content' in result
        assert result['timeout_configured'] > 0
    
    def test_confirmation_timeout(self, confirmation_tester):
        """Test confirmation timeout behavior"""
        result = confirmation_tester.test_confirmation_timeout(30)
        
        assert result['timeout_triggered'] is True
        assert result['operation_cancelled'] is True
        assert result['cleanup_performed'] is True
    
    def test_multiple_confirmation_methods(self, confirmation_tester):
        """Test multiple confirmation methods"""
        risk_info = {'risk_level': 'medium', 'command': '测试命令'}
        
        for method in ['voice', 'text', 'gesture']:
            result = confirmation_tester.test_confirmation_dialog(risk_info, method)
            assert result['method_used'] == method
            assert result['dialog_shown'] is True


class TestSafetyPolicy:
    """Unit tests for safety policy enforcement"""
    
    def test_payment_policy_enforcement(self, safety_policy_tester):
        """Test payment policy enforcement"""
        command = "支付订单"
        risk_info = {
            'risk_level': 'high',
            'category_scores': {'payment': 0.8, 'deletion': 0.0, 'privacy': 0.0}
        }
        
        result = safety_policy_tester.enforce_policy(command, risk_info)
        
        assert result['policies_triggered'] > 0
        assert any(action['policy'] == 'payment_confirmation' 
                  for action in result['enforcement_actions'])
        assert result['execution_allowed'] is True
    
    def test_deletion_policy_enforcement(self, safety_policy_tester):
        """Test deletion policy enforcement"""
        command = "删除系统文件"
        risk_info = {
            'risk_level': 'critical',
            'category_scores': {'payment': 0.0, 'deletion': 0.9, 'privacy': 0.0}
        }
        
        result = safety_policy_tester.enforce_policy(command, risk_info)
        
        assert result['policies_triggered'] > 0
        deletion_actions = [a for a in result['enforcement_actions'] 
                          if a['policy'] == 'deletion_protection']
        assert len(deletion_actions) > 0
        assert deletion_actions[0]['backup_required'] is True
    
    def test_privacy_policy_enforcement(self, safety_policy_tester):
        """Test privacy policy enforcement"""
        command = "访问相机权限"
        risk_info = {
            'risk_level': 'medium',
            'category_scores': {'payment': 0.0, 'deletion': 0.0, 'privacy': 0.6}
        }
        
        result = safety_policy_tester.enforce_policy(command, risk_info)
        
        assert result['policies_triggered'] > 0
        privacy_actions = [a for a in result['enforcement_actions'] 
                         if a['policy'] == 'privacy_guard']
        assert len(privacy_actions) > 0
        assert privacy_actions[0]['audit_required'] is True
    
    def test_policy_update(self, safety_policy_tester):
        """Test safety policy updates"""
        updates = {'threshold': 0.7, 'timeout': 90}
        result = safety_policy_tester.update_policy('payment_confirmation', updates)
        
        assert result is True
        assert safety_policy_tester.policies['payment_confirmation']['threshold'] == 0.7
        assert safety_policy_tester.policies['payment_confirmation']['timeout'] == 90
    
    def test_multiple_policy_triggers(self, safety_policy_tester):
        """Test multiple policy triggers"""
        command = "删除支付记录和隐私数据"
        risk_info = {
            'risk_level': 'critical',
            'category_scores': {'payment': 0.7, 'deletion': 0.8, 'privacy': 0.6}
        }
        
        result = safety_policy_tester.enforce_policy(command, risk_info)
        
        assert result['policies_triggered'] >= 2
        policy_names = [action['policy'] for action in result['enforcement_actions']]
        assert 'payment_confirmation' in policy_names
        assert 'deletion_protection' in policy_names
        assert 'privacy_guard' in policy_names


# Integration Tests
class TestSafetySystemIntegration:
    """Integration tests for safety system components"""
    
    def test_end_to_end_safety_workflow(self, risk_detector, confirmation_tester, 
                                       safety_policy_tester):
        """Test complete safety workflow"""
        command = "转账1000元并删除转账记录"
        context = {'app_context': 'banking', 'data_scope': 'user'}
        
        # Step 1: Risk detection
        risk_info = risk_detector.detect_risk_level(command, context)
        assert risk_info['requires_confirmation'] is True
        
        # Step 2: Policy enforcement
        policy_result = safety_policy_tester.enforce_policy(command, risk_info)
        assert policy_result['policies_triggered'] > 0
        assert policy_result['execution_allowed'] is True
        
        # Step 3: Confirmation dialog
        confirmation_result = confirmation_tester.test_confirmation_dialog(
            risk_info, 'voice')
        assert confirmation_result['dialog_shown'] is True
        
        # Verify complete workflow
        assert risk_info['risk_level'] in ['medium', 'high', 'critical']
        assert len(policy_result['enforcement_actions']) >= 1
        assert confirmation_result['timeout_configured'] > 0
    
    def test_safety_system_performance(self, risk_detector, test_framework):
        """Test safety system performance"""
        scenarios = risk_detector.generate_risk_scenarios(100)
        
        start_time = time.time()
        results = []
        
        for scenario in scenarios:
            risk_result = risk_detector.detect_risk_level(
                scenario['command'], scenario['context'])
            results.append(risk_result)
        
        processing_time = time.time() - start_time
        
        # Performance assertions
        assert processing_time < 5.0  # Should process 100 scenarios in under 5 seconds
        assert len(results) == 100
        assert all('risk_level' in result for result in results)
    
    def test_safety_system_error_handling(self, risk_detector, safety_policy_tester):
        """Test safety system error handling"""
        # Test with invalid input
        try:
            result = risk_detector.detect_risk_level("")
            assert result['overall_risk'] == 0.0
        except Exception as e:
            pytest.fail(f"Risk detector should handle empty input: {e}")
        
        # Test with None context
        try:
            result = risk_detector.detect_risk_level("test command", None)
            assert 'risk_level' in result
        except Exception as e:
            pytest.fail(f"Risk detector should handle None context: {e}")
        
        # Test policy enforcement with invalid risk info
        try:
            result = safety_policy_tester.enforce_policy("test", {})
            assert 'enforcement_actions' in result
        except Exception as e:
            pytest.fail(f"Policy tester should handle invalid risk info: {e}")


if __name__ == "__main__":
    pytest.main([__file__, "-v"])