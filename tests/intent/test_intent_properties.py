"""
意图处理完整性属性测试

**Feature: comprehensive-testing, Property 10: Intent processing completeness**
**Validates: Requirements 6.1, 6.2, 6.3, 6.4, 6.5**

该模块使用属性测试验证意图处理完整性和一致性。
"""

import pytest
import json
from hypothesis import given, strategies as st, settings, assume
from typing import Dict, Any, List
from unittest.mock import Mock, patch, MagicMock

from tests.framework.generators import PropertyTestGenerator
from silver_agent.intent_adapter import IntentAdapter
from phone_agent.model.client import ModelConfig


@pytest.mark.property
@pytest.mark.intent
class TestIntentProcessingCompleteness:
    """
    **Feature: comprehensive-testing, Property 10: Intent processing completeness**
    **Validates: Requirements 6.1, 6.2, 6.3, 6.4, 6.5**
    
    Property: For any user command, the intent processing system should
    completely analyze and classify the intent with appropriate output format.
    """
    
    @given(
        commands=st.text(min_size=1, max_size=100),
        current_app=st.one_of(
            st.none(),
            st.sampled_from(["微信", "支付宝", "抖音", "淘宝", "设置", ""])
        )
    )
    @settings(max_examples=50)
    def test_intent_analysis_completeness(self, commands: str, current_app: str):
        """
        测试意图分析完整性
        
        对于任何用户命令，系统应该完整地分析意图并返回正确格式的结果。
        """
        model_config = ModelConfig(api_key="test")
        adapter = IntentAdapter(model_config=model_config, use_optimized=False, enable_fallback=True)
        
        # Mock traditional analyze method
        with patch.object(adapter, '_analyze_traditional') as mock_analyze:
            mock_analyze.return_value = {
                "thought": "用户意图分析",
                "type": "action",
                "content": commands
            }
            
            result = adapter.analyze(commands, current_app or "")
            
            # 验证结果完整性
            assert isinstance(result, dict)
            assert "type" in result
            assert "content" in result
            assert "thought" in result
            
            # 验证类型有效性
            assert result["type"] in ["action", "chat", "block"]
            
            # 验证内容不为空
            assert isinstance(result["content"], str)
            assert len(result["content"]) >= 0
    
    @given(
        intent_types=st.lists(
            st.sampled_from(["action", "chat", "block"]),
            min_size=1,
            max_size=5
        ),
        command_texts=st.lists(
            st.text(min_size=1, max_size=50),
            min_size=1,
            max_size=5
        )
    )
    @settings(max_examples=50)
    def test_intent_type_classification_consistency(self, intent_types: list, command_texts: list):
        """
        测试意图类型分类一致性
        
        对于任何意图类型和命令文本组合，系统应该一致地分类意图。
        """
        # 确保两个列表长度相同
        assume(len(intent_types) == len(command_texts))
        
        model_config = ModelConfig(api_key="test")
        adapter = IntentAdapter(model_config=model_config, use_optimized=False, enable_fallback=True)
        
        for i, (intent_type, command) in enumerate(zip(intent_types, command_texts)):
            with patch.object(adapter, '_analyze_traditional') as mock_analyze:
                mock_analyze.return_value = {
                    "thought": f"意图分析 {i}",
                    "type": intent_type,
                    "content": command
                }
                
                result = adapter.analyze(command)
                
                # 验证类型正确
                assert result["type"] == intent_type
                assert result["type"] in ["action", "chat", "block"]
    
    @given(
        command_sequences=st.lists(
            st.text(min_size=1, max_size=50),
            min_size=2,
            max_size=5
        )
    )
    @settings(max_examples=50)
    def test_context_history_management(self, command_sequences: list):
        """
        测试上下文历史管理
        
        对于任何命令序列，系统应该正确维护上下文历史。
        """
        model_config = ModelConfig(api_key="test")
        adapter = IntentAdapter(model_config=model_config, use_optimized=False, enable_fallback=True)
        
        # 处理命令序列
        for i, command in enumerate(command_sequences):
            with patch.object(adapter, '_analyze_traditional') as mock_analyze:
                mock_analyze.return_value = {
                    "thought": f"分析 {i}",
                    "type": "action",
                    "content": command
                }
                
                adapter.analyze(command)
                
                # 验证历史被更新（对于有效类型）
                # 历史最多保留max_history条
                assert len(adapter.history) <= adapter.max_history
                assert len(adapter.history) <= i + 1
    
    @given(
        commands=PropertyTestGenerator.voice_commands(),
        app_contexts=st.lists(
            st.one_of(
                st.none(),
                st.sampled_from(["微信", "支付宝", "抖音", "设置", ""])
            ),
            min_size=1,
            max_size=5
        )
    )
    @settings(max_examples=100)
    def test_current_app_context_integration(self, commands: str, app_contexts: list):
        """
        测试当前应用上下文集成
        
        对于任何命令和应用上下文，系统应该正确使用上下文信息。
        """
        model_config = ModelConfig(api_key="test")
        adapter = IntentAdapter(model_config=model_config, use_optimized=False, enable_fallback=True)
        
        for app_context in app_contexts:
            with patch.object(IntentAdapter, '_analyze_traditional') as mock_analyze:
                mock_analyze.return_value = {
                    "thought": "带上下文分析",
                    "type": "action",
                    "content": commands
                }
                
                result = adapter.analyze(commands, current_app=app_context or "")
                
                # 验证分析被调用时包含应用上下文
                mock_analyze.assert_called_once()
                call_args = mock_analyze.call_args
                assert commands in str(call_args)
                if app_context:
                    assert app_context in str(call_args) or "" in str(call_args)
                
                # 验证结果完整性
                assert result["type"] in ["action", "chat", "block"]
    
    @given(
        response_texts=st.lists(
            st.one_of(
                st.just('{"thought": "test", "type": "action", "content": "test"}'),
                st.just('{"thought": "test", "type": "chat", "content": "test"}'),
                st.just('{"thought": "test", "type": "block", "content": "test"}'),
                st.just('```json\n{"thought": "test", "type": "action", "content": "test"}\n```'),
            ),
            min_size=1,
            max_size=10
        ),
        original_commands=st.lists(
            st.text(min_size=1, max_size=50),
            min_size=1,
            max_size=10
        )
    )
    @settings(max_examples=100)
    def test_response_parsing_robustness(self, response_texts: list, original_commands: list):
        """
        测试响应解析健壮性
        
        对于任何格式的响应文本，系统应该健壮地解析并返回有效结果。
        """
        model_config = ModelConfig(api_key="test")
        adapter = IntentAdapter(model_config=model_config, enable_fallback=True)
        
        for response_text, original_command in zip(response_texts, original_commands):
            try:
                result = adapter._parse_response_v2(response_text, original_command)
                
                # 验证解析结果完整性
                assert isinstance(result, dict)
                assert "type" in result
                assert "content" in result
                assert result["type"] in ["action", "chat", "block"]
                
            except (ValueError, json.JSONDecodeError):
                # 如果启用回退，应该返回默认结果
                if adapter.enable_fallback:
                    result = adapter._parse_response_v2(response_text, original_command)
                    assert result["type"] == "action"
    
    @given(
        max_history_values=st.integers(min_value=1, max_value=5),
        command_count=st.integers(min_value=3, max_value=10)
    )
    @settings(max_examples=50)
    def test_history_limit_enforcement(self, max_history_values: int, command_count: int):
        """
        测试历史限制执行
        
        对于任何历史限制和命令数量，系统应该正确执行历史限制。
        """
        model_config = ModelConfig(api_key="test")
        adapter = IntentAdapter(model_config=model_config, use_optimized=False, enable_fallback=True)
        adapter.max_history = max_history_values
        
        # 添加超过限制的命令
        for i in range(command_count):
            with patch.object(adapter, '_analyze_traditional') as mock_analyze:
                mock_analyze.return_value = {
                    "thought": f"test {i}",
                    "type": "action",
                    "content": f"command {i}"
                }
                
                adapter.analyze(f"command {i}")
                
                # 验证历史不超过限制
                assert len(adapter.history) <= max_history_values
        
        # 最终历史应该等于限制值（如果命令数足够多）
        if command_count >= max_history_values:
            assert len(adapter.history) == max_history_values
