"""
对话组件单元测试

**Feature: comprehensive-testing**
**Validates: Requirements 5.2, 5.4, 5.5**

该模块测试SeniorDialogManager的响应生成、意图澄清、困惑检测等功能。
"""

import pytest
from unittest.mock import Mock, MagicMock
from typing import Dict, Any

from silver_agent.dialog.manager import SeniorDialogManager
from silver_agent.config.config import SeniorDialogConfig


@pytest.mark.unit
@pytest.mark.dialog
class TestSeniorDialogManager:
    """测试SeniorDialogManager基本功能"""
    
    def test_dialog_manager_initialization(self):
        """测试对话管理器初始化"""
        dialog_config = SeniorDialogConfig()
        manager = SeniorDialogManager(dialog_config)
        
        assert manager.dialog_config == dialog_config
        assert manager._clarification_rounds == 0
        assert isinstance(manager._conversation_history, list)
        assert len(manager._conversation_history) == 0
    
    def test_clarify_intent_basic(self):
        """测试基本意图澄清"""
        dialog_config = SeniorDialogConfig(max_clarification_rounds=3)
        manager = SeniorDialogManager(dialog_config)
        
        # 第一次澄清
        response = manager.clarify_intent("我想要")
        assert "详细说明" in response or "需求" in response
        
        # 验证澄清轮数增加
        assert manager._clarification_rounds == 1
    
    def test_clarify_intent_max_rounds(self):
        """测试达到最大澄清轮数"""
        dialog_config = SeniorDialogConfig(max_clarification_rounds=2)
        manager = SeniorDialogManager(dialog_config)
        
        # 达到最大轮数
        manager.clarify_intent("test1")
        manager.clarify_intent("test2")
        response = manager.clarify_intent("test3")
        
        # 应该返回重新描述的消息
        assert "重新描述" in response or "没有完全理解" in response
    
    def test_detect_confusion_signals_true(self):
        """测试困惑信号检测 - 检测到困惑"""
        dialog_config = SeniorDialogConfig()
        manager = SeniorDialogManager(dialog_config)
        
        confusion_inputs = [
            "我不懂",
            "我不明白",
            "我不会",
            "怎么操作",
            "什么",
            "哪里"
        ]
        
        for input_text in confusion_inputs:
            assert manager.detect_confusion_signals(input_text) is True, f"Should detect confusion in: {input_text}"
    
    def test_detect_confusion_signals_false(self):
        """测试困惑信号检测 - 未检测到困惑"""
        dialog_config = SeniorDialogConfig()
        manager = SeniorDialogManager(dialog_config)
        
        normal_inputs = [
            "打开微信",
            "发送消息",
            "播放音乐",
            "设置闹钟"
        ]
        
        for input_text in normal_inputs:
            assert manager.detect_confusion_signals(input_text) is False, f"Should not detect confusion in: {input_text}"
    
    def test_generate_friendly_response_patient_style(self):
        """测试生成友好响应 - 耐心风格"""
        dialog_config = SeniorDialogConfig(friendly_response_style="patient")
        manager = SeniorDialogManager(dialog_config)
        
        response = manager.generate_friendly_response("打开微信")
        assert "好的，我来帮您" in response
        assert "打开微信" in response
    
    def test_generate_friendly_response_simple_style(self):
        """测试生成友好响应 - 简单风格"""
        dialog_config = SeniorDialogConfig(friendly_response_style="simple")
        manager = SeniorDialogManager(dialog_config)
        
        response = manager.generate_friendly_response("打开微信")
        assert response.startswith("好的")
    
    def test_generate_friendly_response_detailed_style(self):
        """测试生成友好响应 - 详细风格"""
        dialog_config = SeniorDialogConfig(friendly_response_style="detailed")
        manager = SeniorDialogManager(dialog_config)
        
        response = manager.generate_friendly_response("打开微信")
        assert "详细" in response or "说明" in response
    
    def test_generate_friendly_response_with_context(self):
        """测试带上下文的友好响应生成"""
        dialog_config = SeniorDialogConfig()
        manager = SeniorDialogManager(dialog_config)
        
        context = {"task": "打开应用", "status": "success"}
        response = manager.generate_friendly_response("打开微信", context=context)
        
        assert isinstance(response, str)
        assert len(response) > 0
    
    def test_provide_guidance_enabled(self):
        """测试提供指导 - 启用状态"""
        dialog_config = SeniorDialogConfig(enable_guidance=True)
        manager = SeniorDialogManager(dialog_config)
        
        guidance = manager.provide_guidance("打开微信")
        assert "打开" in guidance or "微信" in guidance
        assert isinstance(guidance, str)
        assert len(guidance) > 0
    
    def test_provide_guidance_disabled(self):
        """测试提供指导 - 禁用状态"""
        dialog_config = SeniorDialogConfig(enable_guidance=False)
        manager = SeniorDialogManager(dialog_config)
        
        guidance = manager.provide_guidance("打开微信")
        assert "打开微信" in guidance or "完成" in guidance
        assert "请稍等" in guidance
    
    def test_provide_guidance_with_keywords(self):
        """测试提供指导 - 带关键词的模板"""
        dialog_config = SeniorDialogConfig(enable_guidance=True)
        manager = SeniorDialogManager(dialog_config)
        
        # 测试不同关键词
        keywords = ["打开", "发送", "购买", "搜索"]
        for keyword in keywords:
            guidance = manager.provide_guidance(f"{keyword}应用")
            assert isinstance(guidance, str)
            assert len(guidance) > 0
    
    def test_suggest_help_enabled(self):
        """测试建议帮助 - 启用状态"""
        dialog_config = SeniorDialogConfig(enable_help_suggestions=True)
        manager = SeniorDialogManager(dialog_config)
        
        help_msg = manager.suggest_help({})
        assert "帮助" in help_msg or "告诉我" in help_msg
    
    def test_suggest_help_disabled(self):
        """测试建议帮助 - 禁用状态"""
        dialog_config = SeniorDialogConfig(enable_help_suggestions=False)
        manager = SeniorDialogManager(dialog_config)
        
        help_msg = manager.suggest_help({})
        assert help_msg == "如果您需要帮助，请告诉我。"
    
    def test_suggest_help_with_error_context(self):
        """测试建议帮助 - 错误上下文"""
        dialog_config = SeniorDialogConfig(enable_help_suggestions=True)
        manager = SeniorDialogManager(dialog_config)
        
        error_context = {"error": "network_error", "message": "连接失败"}
        help_msg = manager.suggest_help(error_context)
        
        assert "问题" in help_msg or "帮助" in help_msg
    
    def test_suggest_help_with_confusion_context(self):
        """测试建议帮助 - 困惑上下文"""
        dialog_config = SeniorDialogConfig(enable_help_suggestions=True)
        manager = SeniorDialogManager(dialog_config)
        
        confusion_context = {"confusion": True, "user_input": "不懂"}
        help_msg = manager.suggest_help(confusion_context)
        
        assert "疑问" in help_msg or "解释" in help_msg or "取消" in help_msg


@pytest.mark.unit
@pytest.mark.dialog
class TestDialogContextManagement:
    """测试对话上下文管理"""
    
    def test_conversation_history_initialization(self):
        """测试对话历史初始化"""
        dialog_config = SeniorDialogConfig()
        manager = SeniorDialogManager(dialog_config)
        
        assert manager._conversation_history == []
    
    def test_clarification_rounds_tracking(self):
        """测试澄清轮数跟踪"""
        dialog_config = SeniorDialogConfig(max_clarification_rounds=5)
        manager = SeniorDialogManager(dialog_config)
        
        assert manager._clarification_rounds == 0
        
        manager.clarify_intent("test1")
        assert manager._clarification_rounds == 1
        
        manager.clarify_intent("test2")
        assert manager._clarification_rounds == 2
    
    def test_dialog_config_access(self):
        """测试对话配置访问"""
        dialog_config = SeniorDialogConfig(
            enable_intent_clarification=True,
            enable_confusion_detection=True,
            max_clarification_rounds=3
        )
        manager = SeniorDialogManager(dialog_config)
        
        assert manager.dialog_config.enable_intent_clarification is True
        assert manager.dialog_config.enable_confusion_detection is True
        assert manager.dialog_config.max_clarification_rounds == 3
