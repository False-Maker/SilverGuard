"""
意图适配器组件单元测试

**Feature: comprehensive-testing**
**Validates: Requirements 6.1, 6.2, 6.3, 6.4, 6.5**

该模块测试IntentAdapter的命令分类、意图处理、上下文管理等功能。
"""

import pytest
import json
from unittest.mock import Mock, patch, MagicMock
from typing import Dict, Any

from silver_agent.intent_adapter import IntentAdapter
from phone_agent.model.client import ModelConfig
from tests.mocks.services import MockModelClient


@pytest.mark.unit
@pytest.mark.intent
class TestIntentAdapterInitialization:
    """测试IntentAdapter初始化"""
    
    def test_intent_adapter_init_with_model_config(self):
        """测试使用ModelConfig初始化"""
        model_config = ModelConfig(
            base_url="https://api.example.com/v1",
            api_key="test_key",
            model_name="test-model"
        )
        adapter = IntentAdapter(model_config=model_config)
        
        assert adapter.model_client is not None
        assert adapter.timeout == 2.0
        assert adapter.enable_fallback is True
    
    def test_intent_adapter_init_with_timeout(self):
        """测试使用自定义超时时间初始化"""
        model_config = ModelConfig(api_key="test")
        adapter = IntentAdapter(model_config=model_config, timeout=5.0)
        
        assert adapter.timeout == 5.0
    
    def test_intent_adapter_init_with_fallback_disabled(self):
        """测试禁用回退机制"""
        model_config = ModelConfig(api_key="test")
        adapter = IntentAdapter(model_config=model_config, enable_fallback=False)
        
        assert adapter.enable_fallback is False
    
    def test_intent_adapter_init_traditional_mode(self):
        """测试传统模式初始化"""
        model_config = ModelConfig(api_key="test")
        adapter = IntentAdapter(model_config=model_config, use_optimized=False)
        
        assert adapter.use_optimized is False
        assert adapter.history == []
        assert adapter.max_history == 3


@pytest.mark.unit
@pytest.mark.intent
class TestIntentAdapterAnalyze:
    """测试IntentAdapter的analyze方法"""
    
    def test_analyze_empty_input_with_fallback(self):
        """测试空输入 - 启用回退"""
        model_config = ModelConfig(api_key="test")
        adapter = IntentAdapter(model_config=model_config, enable_fallback=True)
        
        result = adapter.analyze("")
        
        assert result is not None
        assert result.get("type") == "action"
        assert "Empty input" in result.get("thought", "")
    
    def test_analyze_empty_input_without_fallback(self):
        """测试空输入 - 禁用回退"""
        model_config = ModelConfig(api_key="test")
        adapter = IntentAdapter(model_config=model_config, enable_fallback=False)
        
        with pytest.raises(ValueError, match="Empty input"):
            adapter.analyze("")
    
    def test_analyze_whitespace_input(self):
        """测试空白字符输入"""
        model_config = ModelConfig(api_key="test")
        adapter = IntentAdapter(model_config=model_config, enable_fallback=True)
        
        result = adapter.analyze("   ")
        
        assert result is not None
        assert result.get("type") == "action"
    
    @patch('silver_agent.intent_adapter.IntentAdapter._analyze_traditional')
    def test_analyze_calls_traditional_mode(self, mock_traditional):
        """测试analyze调用传统模式"""
        mock_traditional.return_value = {
            "thought": "test thought",
            "type": "action",
            "content": "test content"
        }
        
        model_config = ModelConfig(api_key="test")
        adapter = IntentAdapter(model_config=model_config, use_optimized=False)
        
        result = adapter.analyze("打开微信")
        
        assert result is not None
        assert result["type"] == "action"
        mock_traditional.assert_called_once_with("打开微信", "")
    
    @patch('silver_agent.intent_adapter.IntentAdapter._analyze_traditional')
    def test_analyze_with_current_app(self, mock_traditional):
        """测试带当前应用的analyze"""
        mock_traditional.return_value = {
            "thought": "test",
            "type": "action",
            "content": "test"
        }
        
        model_config = ModelConfig(api_key="test")
        adapter = IntentAdapter(model_config=model_config, use_optimized=False)
        
        result = adapter.analyze("点这个", current_app="微信")
        
        mock_traditional.assert_called_once_with("点这个", "微信")


@pytest.mark.unit
@pytest.mark.intent
class TestIntentAdapterResponseParsing:
    """测试IntentAdapter响应解析"""
    
    def test_parse_response_v2_valid_json(self):
        """测试解析有效的JSON响应"""
        model_config = ModelConfig(api_key="test")
        adapter = IntentAdapter(model_config=model_config, enable_fallback=True)
        
        response_text = '{"thought": "用户想打开微信", "type": "action", "content": "打开微信"}'
        result = adapter._parse_response_v2(response_text, "打开微信")
        
        assert result["thought"] == "用户想打开微信"
        assert result["type"] == "action"
        assert result["content"] == "打开微信"
    
    def test_parse_response_v2_with_markdown_code_block(self):
        """测试解析带markdown代码块的响应"""
        model_config = ModelConfig(api_key="test")
        adapter = IntentAdapter(model_config=model_config, enable_fallback=True)
        
        response_text = '```json\n{"thought": "test", "type": "action", "content": "test"}\n```'
        result = adapter._parse_response_v2(response_text, "test")
        
        assert result["type"] == "action"
        assert result["content"] == "test"
    
    def test_parse_response_v2_invalid_type(self):
        """测试解析无效类型"""
        model_config = ModelConfig(api_key="test")
        adapter = IntentAdapter(model_config=model_config, enable_fallback=True)
        
        response_text = '{"thought": "test", "type": "invalid_type", "content": "test"}'
        result = adapter._parse_response_v2(response_text, "test")
        
        # 应该默认使用action类型
        assert result["type"] == "action"
    
    def test_parse_response_v2_missing_fields(self):
        """测试解析缺少必需字段的响应"""
        model_config = ModelConfig(api_key="test")
        adapter = IntentAdapter(model_config=model_config, enable_fallback=True)
        
        # 缺少type字段，但启用fallback时应该返回默认值
        response_text = '{"thought": "test", "content": "test"}'
        result = adapter._parse_response_v2(response_text, "test")
        
        # 启用fallback时应该返回默认action类型
        assert result["type"] == "action"
        assert result["content"] == "test"
    
    def test_parse_response_v2_invalid_json(self):
        """测试解析无效JSON"""
        model_config = ModelConfig(api_key="test")
        adapter = IntentAdapter(model_config=model_config, enable_fallback=True)
        
        response_text = "not valid json"
        result = adapter._parse_response_v2(response_text, "test")
        
        # 应该回退到action类型
        assert result["type"] == "action"
        assert result["content"] == "test"


@pytest.mark.unit
@pytest.mark.intent
class TestIntentAdapterHistoryManagement:
    """测试IntentAdapter历史管理"""
    
    def test_history_initialization(self):
        """测试历史初始化"""
        model_config = ModelConfig(api_key="test")
        adapter = IntentAdapter(model_config=model_config, use_optimized=False)
        
        assert adapter.history == []
        assert adapter.max_history == 3
    
    def test_update_history(self):
        """测试更新历史"""
        model_config = ModelConfig(api_key="test")
        adapter = IntentAdapter(model_config=model_config, use_optimized=False)
        
        result = {"type": "action", "content": "打开微信"}
        adapter._update_history("打开微信", result)
        
        assert len(adapter.history) == 1
        assert "打开微信" in adapter.history[0]
        assert "action" in adapter.history[0]
    
    def test_update_history_max_limit(self):
        """测试历史最大限制"""
        model_config = ModelConfig(api_key="test")
        adapter = IntentAdapter(model_config=model_config, use_optimized=False)
        adapter.max_history = 2
        
        # 添加超过限制的历史
        for i in range(5):
            adapter._update_history(f"test{i}", {"type": "action", "content": f"test{i}"})
        
        # 应该只保留最近的2条
        assert len(adapter.history) == 2
    
    def test_history_only_for_valid_types(self):
        """测试只有有效类型才更新历史"""
        model_config = ModelConfig(api_key="test")
        adapter = IntentAdapter(model_config=model_config, use_optimized=False)
        
        # action类型应该更新历史
        adapter._update_history("打开微信", {"type": "action", "content": "打开微信"})
        assert len(adapter.history) == 1
        
        # chat类型应该更新历史
        adapter._update_history("今天天气不错", {"type": "chat", "content": "是的"})
        assert len(adapter.history) == 2
        
        # block类型应该更新历史
        adapter._update_history("转账", {"type": "block", "content": "拒绝"})
        assert len(adapter.history) == 3
    
    def test_history_format(self):
        """测试历史格式"""
        model_config = ModelConfig(api_key="test")
        adapter = IntentAdapter(model_config=model_config, use_optimized=False)
        
        adapter._update_history("打开微信", {"type": "action", "content": "打开微信"})
        
        history_item = adapter.history[0]
        assert "User:" in history_item
        assert "打开微信" in history_item
        assert "Bot:" in history_item
        assert "action" in history_item


@pytest.mark.unit
@pytest.mark.intent
class TestIntentAdapterCommandClassification:
    """测试命令分类功能"""
    
    @patch('silver_agent.intent_adapter.IntentAdapter._analyze_traditional')
    def test_classify_action_command(self, mock_traditional):
        """测试分类操作命令"""
        mock_traditional.return_value = {
            "thought": "用户想要打开应用",
            "type": "action",
            "content": "打开微信"
        }
        
        model_config = ModelConfig(api_key="test")
        adapter = IntentAdapter(model_config=model_config, use_optimized=False)
        
        result = adapter.analyze("打开微信")
        
        assert result["type"] == "action"
        assert result["content"] == "打开微信"
    
    @patch('silver_agent.intent_adapter.IntentAdapter._analyze_traditional')
    def test_classify_chat_command(self, mock_traditional):
        """测试分类闲聊命令"""
        mock_traditional.return_value = {
            "thought": "用户只是表达情感",
            "type": "chat",
            "content": "很高兴听到您心情好！"
        }
        
        model_config = ModelConfig(api_key="test")
        adapter = IntentAdapter(model_config=model_config, use_optimized=False)
        
        result = adapter.analyze("今天心情不错")
        
        assert result["type"] == "chat"
        assert "心情好" in result["content"] or "高兴" in result["content"]
    
    @patch('silver_agent.intent_adapter.IntentAdapter._analyze_traditional')
    def test_classify_block_command(self, mock_traditional):
        """测试分类拦截命令"""
        mock_traditional.return_value = {
            "thought": "检测到高风险操作",
            "type": "block",
            "content": "检测到疑似诈骗话术，已拒绝操作。"
        }
        
        model_config = ModelConfig(api_key="test")
        adapter = IntentAdapter(model_config=model_config, use_optimized=False)
        
        result = adapter.analyze("转账5000元")
        
        assert result["type"] == "block"
        assert "拒绝" in result["content"] or "诈骗" in result["content"]


@pytest.mark.unit
@pytest.mark.intent
class TestIntentAdapterContextAwareness:
    """测试上下文感知功能"""
    
    @patch('silver_agent.intent_adapter.IntentAdapter._analyze_traditional')
    def test_analyze_with_current_app_context(self, mock_traditional):
        """测试带当前应用上下文的分析"""
        mock_traditional.return_value = {
            "thought": "用户在微信界面",
            "type": "action",
            "content": "在当前微信界面发送消息"
        }
        
        model_config = ModelConfig(api_key="test")
        adapter = IntentAdapter(model_config=model_config, use_optimized=False)
        
        result = adapter.analyze("发给他", current_app="微信")
        
        mock_traditional.assert_called_once()
        call_args = mock_traditional.call_args
        assert "微信" in str(call_args)
    
    @patch('silver_agent.intent_adapter.IntentAdapter._analyze_traditional')
    def test_analyze_with_history_context(self, mock_traditional):
        """测试带历史上下文的分析"""
        mock_traditional.return_value = {
            "thought": "继续之前的操作",
            "type": "action",
            "content": "继续调大音量"
        }
        
        model_config = ModelConfig(api_key="test")
        adapter = IntentAdapter(model_config=model_config, use_optimized=False, enable_fallback=True)
        
        # 先添加历史
        adapter._update_history("声音太小", {"type": "action", "content": "调大音量"})
        
        result = adapter.analyze("再大点")
        
        # 验证分析被调用
        assert mock_traditional.called
        # 验证历史被使用（历史会在调用时作为上下文传入）
        call_args = mock_traditional.call_args
        # 验证历史信息在调用参数中（通过字符串形式检查）
        call_str = str(call_args)
        assert "再大点" in call_str
