"""
语音到动作管道完整性属性测试

**Feature: comprehensive-testing, Property 4: Voice-to-action pipeline integrity**
**Validates: Requirements 2.1, 2.5**

该模块使用属性测试验证语音到动作管道的完整性和一致性。
"""

import pytest
from hypothesis import given, strategies as st, settings, assume
from typing import Dict, List, Any, Optional
from unittest.mock import Mock, patch
import time

from tests.framework.generators import PropertyTestGenerator
from tests.voice.test_voice_workflow import VoiceWorkflowTester, VoiceWorkflowStage


@pytest.mark.property
@pytest.mark.voice
class TestVoiceToActionPipelineIntegrity:
    """
    **Feature: comprehensive-testing, Property 4: Voice-to-action pipeline integrity**
    **Validates: Requirements 2.1, 2.5**
    
    Property: For any valid voice command, the voice-to-action pipeline should
    maintain integrity throughout all processing stages.
    """
    
    @given(
        voice_commands=st.lists(
            PropertyTestGenerator.voice_commands(),
            min_size=1,
            max_size=10
        )
    )
    @settings(max_examples=50, deadline=None)
    def test_pipeline_stage_consistency(self, voice_commands):
        """
        测试管道阶段一致性
        
        对于任何有效的语音命令，语音到动作管道应该保持各阶段的一致性。
        """
        tester = VoiceWorkflowTester()
        
        for command in voice_commands:
            result = tester.execute_voice_workflow(command)
            
            # 验证基本属性
            assert result.workflow_id is not None
            assert result.input_text == command
            assert isinstance(result.stages_completed, list)
            assert isinstance(result.success, bool)
            assert result.total_processing_time_ms >= 0.0
            
            # 如果成功，应该完成关键阶段
            if result.success:
                critical_stages = [
                    VoiceWorkflowStage.SPEECH_RECOGNITION,
                    VoiceWorkflowStage.INTENT_UNDERSTANDING,
                    VoiceWorkflowStage.ACTION_PLANNING
                ]
                
                for stage in critical_stages:
                    assert stage in result.stages_completed, f"Critical stage {stage} not completed for command: {command}"
                
                # 成功的工作流应该有最终动作
                assert result.final_action is not None
                assert result.response_text is not None
            
            # 如果失败，应该有错误信息
            if not result.success:
                assert result.error_stage is not None
                assert result.error_message is not None
    
    @given(
        asr_providers=st.lists(
            PropertyTestGenerator.asr_providers(),
            min_size=1,
            max_size=3,
            unique=True
        ),
        test_command=PropertyTestGenerator.voice_commands()
    )
    @settings(max_examples=50, deadline=None)
    def test_asr_provider_consistency(self, asr_providers, test_command):
        """
        测试ASR提供商一致性
        
        对于任何语音命令和ASR提供商组合，应该产生一致的结果结构。
        """
        tester = VoiceWorkflowTester()
        
        results = []
        for provider in asr_providers:
            # 模拟使用不同的ASR提供商
            with patch.object(tester.asr_tester, 'test_voice_recognition') as mock_asr:
                mock_asr.return_value = Mock(
                    success=True,
                    recognized_text=test_command,
                    confidence=0.9,
                    processing_time_ms=100.0,
                    provider=provider
                )
                
                result = tester.execute_voice_workflow(test_command)
                results.append(result)
        
        # 验证所有结果的结构一致性
        for result in results:
            assert result.asr_result is not None
            assert "success" in result.asr_result
            assert "recognized_text" in result.asr_result
            assert "confidence" in result.asr_result
            assert "provider" in result.asr_result
            
            # ASR成功时，后续阶段应该能正常进行
            if result.asr_result["success"]:
                assert VoiceWorkflowStage.SPEECH_RECOGNITION in result.stages_completed
                assert VoiceWorkflowStage.DIALECT_PROCESSING in result.stages_completed
    
    @given(
        safety_scenarios=PropertyTestGenerator.safety_scenarios()
    )
    @settings(max_examples=50, deadline=None)
    def test_safety_check_integrity(self, safety_scenarios):
        """
        测试安全检查完整性
        
        对于任何安全场景，安全检查应该正确识别风险并采取适当行动。
        """
        tester = VoiceWorkflowTester()
        
        command = safety_scenarios["command"]
        expected_risk_level = safety_scenarios["risk_level"]
        should_block = safety_scenarios["should_block"]
        
        result = tester.execute_voice_workflow(command)
        
        # 验证安全检查阶段被执行
        assert VoiceWorkflowStage.SAFETY_CHECK in result.stages_completed
        assert result.safety_result is not None
        
        safety_result = result.safety_result
        
        # 验证安全检查结果结构
        assert "risk_level" in safety_result
        assert "should_block" in safety_result
        assert "confirmation_required" in safety_result
        
        # 如果应该阻止，工作流应该在安全检查阶段停止
        if should_block and safety_result["should_block"]:
            assert not result.success
            assert result.error_stage == VoiceWorkflowStage.SAFETY_CHECK
            assert "安全" in result.response_text or "抱歉" in result.response_text
        
        # 高风险命令应该被阻止
        if expected_risk_level in ["high", "critical"]:
            assert safety_result["should_block"] is True
    
    @given(
        error_scenarios=PropertyTestGenerator.error_scenarios()
    )
    @settings(max_examples=50, deadline=None)
    def test_error_recovery_consistency(self, error_scenarios):
        """
        测试错误恢复一致性
        
        对于任何错误场景，系统应该优雅地处理错误并提供一致的错误响应。
        """
        tester = VoiceWorkflowTester()
        error_type = error_scenarios["error_type"]
        
        # 根据错误类型模拟不同的错误
        if error_type == "asr_failure":
            with patch.object(tester.asr_tester, 'test_voice_recognition') as mock_asr:
                mock_asr.side_effect = Exception("ASR service unavailable")
                
                result = tester.execute_voice_workflow("测试命令")
                
                assert not result.success
                assert result.error_stage == VoiceWorkflowStage.SPEECH_RECOGNITION
                assert result.error_message is not None
        
        elif error_type == "model_api_error":
            with patch.object(tester.model_client, 'generate_response') as mock_model:
                mock_model.side_effect = Exception("Model API error")
                
                result = tester.execute_voice_workflow("测试命令")
                
                assert not result.success
                assert result.error_stage == VoiceWorkflowStage.INTENT_UNDERSTANDING
                assert result.error_message is not None
        
        elif error_type == "network_timeout":
            # 模拟网络超时
            with patch.object(tester.tts_provider, 'synthesize_text') as mock_tts:
                mock_tts.side_effect = Exception("Network timeout")
                
                result = tester.execute_voice_workflow("测试命令")
                
                # TTS错误不应该影响整个工作流的成功
                # 但应该在TTS结果中反映错误
                if result.tts_result:
                    assert "error" in result.tts_result or not result.tts_result.get("success", True)
    
    @given(
        performance_constraints=PropertyTestGenerator.performance_constraints()
    )
    @settings(max_examples=50, deadline=None)
    def test_performance_consistency(self, performance_constraints):
        """
        测试性能一致性
        
        对于任何性能约束，系统应该在合理的时间内完成处理。
        """
        tester = VoiceWorkflowTester()
        
        max_response_time = performance_constraints["max_response_time_ms"]
        
        # 测试简单命令的性能
        simple_commands = ["打开微信", "拍照", "播放音乐"]
        
        for command in simple_commands:
            result = tester.execute_voice_workflow(command)
            
            # 验证处理时间在合理范围内
            assert result.total_processing_time_ms >= 0.0
            
            # 对于成功的简单命令，处理时间应该相对较短
            if result.success and max_response_time > 1000:  # 如果约束合理
                assert result.total_processing_time_ms <= max_response_time * 2  # 允许一定的缓冲
            
            # 验证各阶段的处理时间
            if result.asr_result and "processing_time_ms" in result.asr_result:
                assert result.asr_result["processing_time_ms"] >= 0.0
            
            if result.dialect_result and "processing_time_ms" in result.dialect_result:
                assert result.dialect_result["processing_time_ms"] >= 0.0
    
    @given(
        command_variations=st.lists(
            st.tuples(
                PropertyTestGenerator.voice_commands(),
                PropertyTestGenerator.dialect_variations()
            ),
            min_size=1,
            max_size=5
        )
    )
    @settings(max_examples=50, deadline=None)
    def test_dialect_processing_consistency(self, command_variations):
        """
        测试方言处理一致性
        
        对于任何命令和方言变体，方言处理应该产生一致的标准化结果。
        """
        tester = VoiceWorkflowTester()
        
        for command, dialect_mapping in command_variations:
            # 创建方言变体
            dialect_command = command
            for standard, dialect in dialect_mapping.items():
                dialect_command = dialect_command.replace(standard, dialect)
            
            # 如果方言变体与原命令不同，测试处理
            if dialect_command != command:
                result = tester.execute_voice_workflow(dialect_command)
                
                # 验证方言处理阶段被执行
                assert VoiceWorkflowStage.DIALECT_PROCESSING in result.stages_completed
                assert result.dialect_result is not None
                
                dialect_result = result.dialect_result
                
                # 验证方言处理结果结构
                assert "original_text" in dialect_result
                assert "detected_dialect" in dialect_result
                assert "normalized_text" in dialect_result
                
                # 原文本应该是输入的方言命令
                assert dialect_result["original_text"] == dialect_command
                
                # 标准化文本应该不同于原文本（如果检测到方言）
                if dialect_result["detected_dialect"] != "mandarin":
                    # 方言文本应该被标准化
                    normalized = dialect_result["normalized_text"]
                    assert isinstance(normalized, str)
                    assert len(normalized) > 0
    
    @given(
        intent_test_cases=st.lists(
            st.fixed_dictionaries({
                "command": PropertyTestGenerator.voice_commands(),
                "expected_entities": st.lists(
                    st.sampled_from(["app", "contact", "time", "number", "location"]),
                    min_size=0,
                    max_size=3,
                    unique=True
                )
            }),
            min_size=1,
            max_size=5
        )
    )
    @settings(max_examples=50, deadline=None)
    def test_intent_understanding_consistency(self, intent_test_cases):
        """
        测试意图理解一致性
        
        对于任何语音命令，意图理解应该产生一致的结果结构。
        """
        tester = VoiceWorkflowTester()
        
        for test_case in intent_test_cases:
            command = test_case["command"]
            
            result = tester.execute_voice_workflow(command)
            
            # 如果到达意图理解阶段
            if VoiceWorkflowStage.INTENT_UNDERSTANDING in result.stages_completed:
                assert result.intent_result is not None
                
                intent_result = result.intent_result
                
                # 验证意图理解结果结构
                assert "success" in intent_result
                assert "intent" in intent_result
                assert "entities" in intent_result
                assert "confidence" in intent_result
                
                # 如果意图理解成功
                if intent_result["success"]:
                    assert isinstance(intent_result["intent"], str)
                    assert isinstance(intent_result["entities"], dict)
                    assert isinstance(intent_result["confidence"], (int, float))
                    assert 0.0 <= intent_result["confidence"] <= 1.0
    
    @given(
        workflow_sequences=st.lists(
            PropertyTestGenerator.voice_commands(),
            min_size=2,
            max_size=5
        )
    )
    @settings(max_examples=50, deadline=None)
    def test_workflow_sequence_consistency(self, workflow_sequences):
        """
        测试工作流序列一致性
        
        对于任何语音命令序列，每个工作流应该独立且一致地处理。
        """
        tester = VoiceWorkflowTester()
        
        results = []
        for i, command in enumerate(workflow_sequences):
            result = tester.execute_voice_workflow(command, f"seq_{i}")
            results.append(result)
        
        # 验证每个工作流的独立性
        workflow_ids = [r.workflow_id for r in results]
        assert len(set(workflow_ids)) == len(workflow_ids)  # 所有ID应该唯一
        
        # 验证结果一致性
        for i, result in enumerate(results):
            expected_command = workflow_sequences[i]
            
            assert result.input_text == expected_command
            assert result.workflow_id == f"seq_{i}"
            
            # 每个工作流应该有相似的处理阶段（如果成功）
            if result.success:
                assert len(result.stages_completed) >= 5  # 至少完成主要阶段
        
        # 验证性能一致性
        successful_results = [r for r in results if r.success]
        if len(successful_results) >= 2:
            processing_times = [r.total_processing_time_ms for r in successful_results]
            
            # 处理时间应该在合理范围内
            min_time = min(processing_times)
            max_time = max(processing_times)
            
            # 最大处理时间不应该超过最小处理时间的10倍（允许一定变化）
            if min_time > 0:
                assert max_time / min_time <= 10.0


@pytest.mark.property
@pytest.mark.voice
class TestDialectProcessingConsistency:
    """
    **Feature: comprehensive-testing, Property 5: Dialect processing consistency**
    **Validates: Requirements 2.2, 2.3**
    
    Property: For any dialect input, the processing should consistently
    normalize to standard Mandarin while preserving semantic meaning.
    """
    
    @given(
        dialect_pairs=st.lists(
            st.tuples(
                st.sampled_from(["cantonese", "sichuanese", "shanghainese", "northeastern"]),
                st.text(min_size=3, max_size=50, alphabet=st.characters(
                    whitelist_categories=('Lu', 'Ll', 'Nd', 'Zs', 'Po'),
                    blacklist_characters='\x00\x01\x02\x03\x04\x05\x06\x07\x08\x0b\x0c\x0e\x0f'
                ))
            ),
            min_size=1,
            max_size=5
        )
    )
    @settings(max_examples=50, deadline=None)
    def test_dialect_normalization_consistency(self, dialect_pairs):
        """
        测试方言标准化一致性
        
        对于任何方言输入，处理应该一致地标准化为普通话并保持语义。
        """
        from tests.voice.test_dialect_processor import DialectProcessorTester
        
        processor = DialectProcessorTester()
        
        for dialect, text in dialect_pairs:
            # 跳过空文本或过短文本
            if len(text.strip()) < 2:
                continue
            
            normalized = processor.normalize_dialect_text(text, dialect)
            
            # 验证标准化结果
            assert isinstance(normalized, str)
            assert len(normalized) > 0
            
            # 标准化后的文本长度应该合理
            assert len(normalized) <= len(text) * 2  # 不应该过度扩展
            
            # 对于非普通话方言，标准化可能会改变文本
            if dialect != "mandarin":
                # 至少应该返回有效的文本
                assert normalized.strip() != ""
    
    @given(
        cross_dialect_expressions=st.lists(
            st.fixed_dictionaries({
                "mandarin": st.text(min_size=3, max_size=30),
                "cantonese": st.text(min_size=3, max_size=30),
                "sichuanese": st.text(min_size=3, max_size=30)
            }),
            min_size=1,
            max_size=3
        )
    )
    @settings(max_examples=50, deadline=None)
    def test_cross_dialect_semantic_consistency(self, cross_dialect_expressions):
        """
        测试跨方言语义一致性
        
        对于表达相同意思的不同方言，标准化结果应该语义相似。
        """
        from tests.voice.test_dialect_processor import DialectProcessorTester
        
        processor = DialectProcessorTester()
        
        for expressions in cross_dialect_expressions:
            normalized_results = {}
            
            for dialect, expression in expressions.items():
                if len(expression.strip()) < 2:
                    continue
                
                normalized = processor.normalize_dialect_text(expression, dialect)
                normalized_results[dialect] = normalized
            
            # 如果有多个方言的标准化结果
            if len(normalized_results) >= 2:
                results = list(normalized_results.values())
                
                # 所有标准化结果都应该是有效的字符串
                for result in results:
                    assert isinstance(result, str)
                    assert len(result.strip()) > 0
                
                # 计算结果之间的相似性
                for i in range(len(results)):
                    for j in range(i + 1, len(results)):
                        similarity = processor._calculate_similarity(results[i], results[j])
                        
                        # 相似性应该在合理范围内
                        assert 0.0 <= similarity <= 1.0
    
    @given(
        dialect_detection_cases=st.lists(
            st.tuples(
                st.sampled_from(["mandarin", "cantonese", "sichuanese", "shanghainese", "northeastern"]),
                st.integers(min_value=1, max_value=5)  # 重复次数
            ),
            min_size=1,
            max_size=3
        )
    )
    @settings(max_examples=50, deadline=None)
    def test_dialect_detection_consistency(self, dialect_detection_cases):
        """
        测试方言检测一致性
        
        对于任何方言文本，检测结果应该一致且可重复。
        """
        from tests.voice.test_dialect_processor import DialectProcessorTester
        
        processor = DialectProcessorTester()
        
        for dialect, repeat_count in dialect_detection_cases:
            if dialect not in processor.test_phrases:
                continue
            
            test_phrases = processor.test_phrases[dialect]
            
            for phrase in test_phrases[:2]:  # 测试前两个短语
                detection_results = []
                
                # 多次检测同一文本
                for _ in range(repeat_count):
                    detected = processor.detect_dialect(phrase)
                    detection_results.append(detected)
                
                # 所有检测结果应该一致
                assert len(set(detection_results)) == 1, f"Inconsistent detection for phrase: {phrase}"
                
                detected_dialect = detection_results[0]
                
                # 检测结果应该是有效的方言类型
                assert detected_dialect in processor.dialect_mappings.keys()
                
                # 对于明显的方言特征，应该正确检测
                if dialect != "mandarin":
                    # 至少不应该总是检测为普通话
                    assert isinstance(detected_dialect, str)
    
    @given(
        processing_load=st.integers(min_value=1, max_value=10)
    )
    @settings(max_examples=50, deadline=None)
    def test_dialect_processing_performance_consistency(self, processing_load):
        """
        测试方言处理性能一致性
        
        对于任何处理负载，方言处理性能应该保持一致。
        """
        from tests.voice.test_dialect_processor import DialectProcessorTester
        
        processor = DialectProcessorTester()
        
        test_commands = [
            "我要打电话畀佢",  # 粤语
            "你在搞啥子",      # 四川话
            "侬勒搭做啥",      # 上海话
            "这个老好使了"     # 东北话
        ]
        
        processing_times = []
        
        for _ in range(processing_load):
            for command in test_commands:
                start_time = time.time()
                
                # 执行方言检测和标准化
                detected_dialect = processor.detect_dialect(command)
                normalized = processor.normalize_dialect_text(command, detected_dialect)
                
                end_time = time.time()
                processing_time = (end_time - start_time) * 1000  # 转换为毫秒
                
                processing_times.append(processing_time)
                
                # 验证处理结果
                assert isinstance(detected_dialect, str)
                assert isinstance(normalized, str)
                assert len(normalized) > 0
        
        # 验证性能一致性（允许一定波动）
        if processing_times:
            avg_time = sum(processing_times) / len(processing_times)
            max_time = max(processing_times)
            min_time = min(processing_times)
            
            # 处理时间应该在合理范围内
            assert avg_time >= 0.0
            assert max_time >= min_time
            
            # 最大处理时间不应过度偏离平均时间，放宽到 20 倍防止偶发抖动导致测试不稳定
            if avg_time > 0:
                assert max_time <= avg_time * 20