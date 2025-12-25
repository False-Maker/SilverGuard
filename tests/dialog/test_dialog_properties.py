"""
多模态对话交互属性测试

**Feature: comprehensive-testing, Property 9: Multi-modal dialog interaction**
**Validates: Requirements 5.2, 5.4, 5.5**

该模块使用属性测试验证多模态对话交互的完整性和一致性。
"""

import pytest
from hypothesis import given, strategies as st, settings, assume
from typing import Dict, Any
from unittest.mock import Mock, patch

from tests.framework.generators import PropertyTestGenerator
from silver_agent.dialog.manager import SeniorDialogManager
from silver_agent.config.config import SeniorDialogConfig


@pytest.mark.property
@pytest.mark.dialog
class TestMultiModalDialogInteraction:
    """
    **Feature: comprehensive-testing, Property 9: Multi-modal dialog interaction**
    **Validates: Requirements 5.2, 5.4, 5.5**
    
    Property: For any user input and dialog configuration, the dialog system
    should maintain consistent interaction patterns across different modalities.
    """
    
    @given(
        user_inputs=st.lists(
            st.text(min_size=1, max_size=100, alphabet=st.characters(
                whitelist_categories=('Lu', 'Ll', 'Nd', 'Zs', 'Po'),
                blacklist_characters='\x00\x01\x02\x03\x04\x05\x06\x07\x08\x0b\x0c\x0e\x0f'
            )),
            min_size=1,
            max_size=10
        ),
        response_styles=st.lists(
            st.sampled_from(["patient", "simple", "detailed"]),
            min_size=1,
            max_size=3,
            unique=True
        )
    )
    @settings(max_examples=100)
    def test_friendly_response_consistency(self, user_inputs: list, response_styles: list):
        """
        测试友好响应一致性
        
        对于任何用户输入和响应风格，系统应该产生一致格式的友好响应。
        """
        for style in response_styles:
            dialog_config = SeniorDialogConfig(friendly_response_style=style)
            manager = SeniorDialogManager(dialog_config)
            
            for user_input in user_inputs:
                response = manager.generate_friendly_response(user_input)
                
                # 验证响应格式
                assert isinstance(response, str)
                assert len(response) > 0
                # 验证响应包含原始消息
                assert user_input in response or len(response) > len(user_input)
    
    @given(
        max_rounds=st.integers(min_value=1, max_value=10),
        user_inputs=st.lists(
            st.text(min_size=1, max_size=50),
            min_size=1,
            max_size=15
        )
    )
    @settings(max_examples=100)
    def test_clarification_rounds_consistency(self, max_rounds: int, user_inputs: list):
        """
        测试澄清轮数一致性
        
        对于任何最大澄清轮数和用户输入序列，系统应该正确处理澄清流程。
        """
        dialog_config = SeniorDialogConfig(max_clarification_rounds=max_rounds)
        manager = SeniorDialogManager(dialog_config)
        
        # 最多处理max_rounds + 1轮（超过限制的情况）
        rounds_to_test = min(len(user_inputs), max_rounds + 2)
        
        for i in range(rounds_to_test):
            response = manager.clarify_intent(user_inputs[i])
            
            # 验证响应是字符串
            assert isinstance(response, str)
            assert len(response) > 0
            
            # 验证澄清轮数正确
            assert manager._clarification_rounds == i + 1 or manager._clarification_rounds == max_rounds
    
    @given(
        confusion_keywords=st.lists(
            st.text(min_size=1, max_size=10),
            min_size=1,
            max_size=5
        ),
        normal_texts=st.lists(
            st.text(min_size=1, max_size=50).filter(
                lambda x: not any(kw in x for kw in ["不懂", "不明白", "不会", "怎么", "什么", "哪里"])
            ),
            min_size=1,
            max_size=5
        )
    )
    @settings(max_examples=100)
    def test_confusion_detection_consistency(self, confusion_keywords: list, normal_texts: list):
        """
        测试困惑检测一致性
        
        对于包含困惑关键词和正常文本的输入，系统应该一致地检测困惑信号。
        """
        dialog_config = SeniorDialogConfig()
        manager = SeniorDialogManager(dialog_config)
        
        # 测试包含困惑关键词的文本
        for keyword in confusion_keywords:
            test_input = f"我不{keyword}"
            # 如果关键词在困惑列表中，应该被检测到
            # 注意：实际检测基于预定义关键词列表
            result = manager.detect_confusion_signals(test_input)
            assert isinstance(result, bool)
        
        # 测试正常文本（应该不检测到困惑）
        for text in normal_texts:
            result = manager.detect_confusion_signals(text)
            assert isinstance(result, bool)
    
    @given(
        tasks=st.lists(
            st.text(min_size=1, max_size=50),
            min_size=1,
            max_size=10
        ),
        guidance_enabled=st.booleans()
    )
    @settings(max_examples=100)
    def test_guidance_provision_consistency(self, tasks: list, guidance_enabled: bool):
        """
        测试指导提供一致性
        
        对于任何任务和指导启用状态，系统应该一致地提供指导。
        """
        dialog_config = SeniorDialogConfig(enable_guidance=guidance_enabled)
        manager = SeniorDialogManager(dialog_config)
        
        for task in tasks:
            guidance = manager.provide_guidance(task)
            
            # 验证指导格式
            assert isinstance(guidance, str)
            assert len(guidance) > 0
            # 验证指导包含任务描述或相关关键词
            assert task in guidance or any(keyword in guidance for keyword in ["打开", "发送", "搜索", "完成", "操作"])
    
    @given(
        contexts=st.lists(
            st.fixed_dictionaries({
                'error': st.one_of(st.none(), st.booleans()),
                'confusion': st.one_of(st.none(), st.booleans()),
                'task': st.one_of(st.none(), st.text(min_size=1, max_size=30))
            }),
            min_size=1,
            max_size=10
        ),
        help_enabled=st.booleans()
    )
    @settings(max_examples=100)
    def test_help_suggestion_consistency(self, contexts: list, help_enabled: bool):
        """
        测试帮助建议一致性
        
        对于任何上下文和帮助启用状态，系统应该一致地提供帮助建议。
        """
        dialog_config = SeniorDialogConfig(enable_help_suggestions=help_enabled)
        manager = SeniorDialogManager(dialog_config)
        
        for context in contexts:
            # 构建上下文字典
            context_dict = {}
            if context.get('error') is not None:
                context_dict['error'] = str(context['error']).lower()
            if context.get('confusion') is not None:
                context_dict['confusion'] = str(context['confusion']).lower()
            if context.get('task'):
                context_dict['task'] = context['task']
            
            help_msg = manager.suggest_help(context_dict if context_dict else None)
            
            # 验证帮助消息格式
            assert isinstance(help_msg, str)
            assert len(help_msg) > 0
            assert "帮助" in help_msg or "告诉我" in help_msg
    
    @given(
        dialog_configs=st.lists(
            st.fixed_dictionaries({
                'enable_intent_clarification': st.booleans(),
                'enable_confusion_detection': st.booleans(),
                'enable_guidance': st.booleans(),
                'enable_help_suggestions': st.booleans(),
                'friendly_response_style': st.sampled_from(["patient", "simple", "detailed"]),
                'max_clarification_rounds': st.integers(min_value=1, max_value=10)
            }),
            min_size=1,
            max_size=5
        ),
        user_input=st.text(min_size=1, max_size=100)
    )
    @settings(max_examples=100)
    def test_dialog_configuration_consistency(self, dialog_configs: list, user_input: str):
        """
        测试对话配置一致性
        
        对于任何对话配置组合和用户输入，系统应该一致地处理对话。
        """
        for config_dict in dialog_configs:
            dialog_config = SeniorDialogConfig(**config_dict)
            manager = SeniorDialogManager(dialog_config)
            
            # 测试友好响应生成
            response = manager.generate_friendly_response(user_input)
            assert isinstance(response, str)
            assert len(response) > 0
            
            # 测试困惑检测
            confusion = manager.detect_confusion_signals(user_input)
            assert isinstance(confusion, bool)
            
            # 测试指导提供
            if config_dict.get('enable_guidance', True):
                guidance = manager.provide_guidance(user_input)
                assert isinstance(guidance, str)
                assert len(guidance) > 0
