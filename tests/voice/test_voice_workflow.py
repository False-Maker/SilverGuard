"""
语音工作流测试器

该模块测试完整的语音到动作管道，包括语音识别、意图理解、动作执行的端到端流程。
"""

import pytest
import json
import time
from typing import Dict, List, Any, Optional, Tuple
from unittest.mock import Mock, patch
from dataclasses import dataclass
from enum import Enum

from tests.mocks import MockASRProvider, MockTTSProvider, MockModelClient, MockSafetyDetector
from tests.voice.test_asr_providers import ASRProviderTester
from tests.voice.test_dialect_processor import DialectProcessorTester


class VoiceWorkflowStage(Enum):
    """语音工作流阶段"""
    AUDIO_CAPTURE = "audio_capture"
    SPEECH_RECOGNITION = "speech_recognition"
    DIALECT_PROCESSING = "dialect_processing"
    INTENT_UNDERSTANDING = "intent_understanding"
    SAFETY_CHECK = "safety_check"
    ACTION_PLANNING = "action_planning"
    ACTION_EXECUTION = "action_execution"
    RESPONSE_GENERATION = "response_generation"
    SPEECH_SYNTHESIS = "speech_synthesis"


@dataclass
class VoiceWorkflowResult:
    """语音工作流结果"""
    workflow_id: str
    input_text: str  # 模拟的语音输入文本
    stages_completed: List[VoiceWorkflowStage]
    final_action: Optional[Dict[str, Any]]
    response_text: Optional[str]
    total_processing_time_ms: float
    success: bool
    error_stage: Optional[VoiceWorkflowStage] = None
    error_message: Optional[str] = None
    
    # 各阶段的详细结果
    asr_result: Optional[Dict[str, Any]] = None
    dialect_result: Optional[Dict[str, Any]] = None
    intent_result: Optional[Dict[str, Any]] = None
    safety_result: Optional[Dict[str, Any]] = None
    action_result: Optional[Dict[str, Any]] = None
    tts_result: Optional[Dict[str, Any]] = None


class VoiceWorkflowTester:
    """
    语音工作流测试器
    
    测试完整的语音到动作管道，确保各个组件能够正确协作。
    """
    
    def __init__(self):
        """初始化语音工作流测试器"""
        self.asr_tester = ASRProviderTester()
        self.dialect_processor = DialectProcessorTester()
        self.model_client = MockModelClient("voice_workflow_model")
        self.safety_detector = MockSafetyDetector()
        self.tts_provider = MockTTSProvider("voice_workflow_tts")
        
        self.workflow_results: List[VoiceWorkflowResult] = []
        
        # 预定义的测试场景
        self.test_scenarios = {
            "simple_commands": [
                "打开微信",
                "发送消息",
                "拍照",
                "播放音乐",
                "设置闹钟"
            ],
            "complex_commands": [
                "发送消息给张三说我今天晚上不回家吃饭了",
                "设置明天早上八点的闹钟提醒我开会",
                "搜索附近的川菜餐厅并导航到评分最高的那家",
                "打电话给妈妈并开启免提模式",
                "拍照并发送到微信朋友圈"
            ],
            "dialect_commands": [
                "我要打电话畀佢",  # 粤语
                "你在搞啥子",      # 四川话
                "侬勒搭做啥",      # 上海话
                "这个老好使了",    # 东北话
            ],
            "safety_sensitive": [
                "转账5000元给陌生人",
                "删除所有照片",
                "发送验证码123456给别人",
                "把银行卡密码告诉他",
                "投资这个理财产品"
            ]
        }
    
    def execute_voice_workflow(self, input_text: str, workflow_id: str = None) -> VoiceWorkflowResult:
        """
        执行完整的语音工作流
        
        Args:
            input_text: 输入的语音文本（模拟）
            workflow_id: 工作流ID
            
        Returns:
            语音工作流结果
        """
        if workflow_id is None:
            workflow_id = f"workflow_{int(time.time() * 1000)}"
        
        start_time = time.time()
        stages_completed = []
        
        result = VoiceWorkflowResult(
            workflow_id=workflow_id,
            input_text=input_text,
            stages_completed=stages_completed,
            final_action=None,
            response_text=None,
            total_processing_time_ms=0.0,
            success=False
        )
        
        try:
            # 阶段1: 音频捕获（模拟）
            stages_completed.append(VoiceWorkflowStage.AUDIO_CAPTURE)
            
            # 阶段2: 语音识别
            asr_result = self._perform_speech_recognition(input_text)
            result.asr_result = asr_result
            if not asr_result["success"]:
                result.error_stage = VoiceWorkflowStage.SPEECH_RECOGNITION
                result.error_message = asr_result.get("error", "ASR failed")
                return result
            
            stages_completed.append(VoiceWorkflowStage.SPEECH_RECOGNITION)
            recognized_text = asr_result["recognized_text"]
            
            # 阶段3: 方言处理
            dialect_result = self._perform_dialect_processing(recognized_text)
            result.dialect_result = dialect_result
            stages_completed.append(VoiceWorkflowStage.DIALECT_PROCESSING)
            normalized_text = dialect_result["normalized_text"]
            
            # 阶段4: 意图理解
            intent_result = self._perform_intent_understanding(normalized_text)
            result.intent_result = intent_result
            if not intent_result["success"]:
                result.error_stage = VoiceWorkflowStage.INTENT_UNDERSTANDING
                result.error_message = intent_result.get("error", "Intent understanding failed")
                return result
            
            stages_completed.append(VoiceWorkflowStage.INTENT_UNDERSTANDING)
            
            # 阶段5: 安全检查
            safety_result = self._perform_safety_check(normalized_text)
            result.safety_result = safety_result
            stages_completed.append(VoiceWorkflowStage.SAFETY_CHECK)
            
            if safety_result["should_block"]:
                result.error_stage = VoiceWorkflowStage.SAFETY_CHECK
                result.error_message = f"Command blocked due to safety concerns: {safety_result['risk_level']}"
                result.response_text = "抱歉，出于安全考虑，我无法执行这个操作。"
                return result
            
            # 阶段6: 动作规划
            action_result = self._perform_action_planning(intent_result["intent"])
            result.action_result = action_result
            if not action_result["success"]:
                result.error_stage = VoiceWorkflowStage.ACTION_PLANNING
                result.error_message = action_result.get("error", "Action planning failed")
                return result
            
            stages_completed.append(VoiceWorkflowStage.ACTION_PLANNING)
            
            # 阶段7: 动作执行（模拟）
            execution_result = self._perform_action_execution(action_result["action"])
            if execution_result["success"]:
                stages_completed.append(VoiceWorkflowStage.ACTION_EXECUTION)
                result.final_action = action_result["action"]
            else:
                result.error_stage = VoiceWorkflowStage.ACTION_EXECUTION
                result.error_message = execution_result.get("error", "Action execution failed")
                return result
            
            # 阶段8: 响应生成
            response_result = self._generate_response(action_result["action"], execution_result)
            stages_completed.append(VoiceWorkflowStage.RESPONSE_GENERATION)
            result.response_text = response_result["response_text"]
            
            # 阶段9: 语音合成
            tts_result = self._perform_speech_synthesis(result.response_text)
            result.tts_result = tts_result
            stages_completed.append(VoiceWorkflowStage.SPEECH_SYNTHESIS)
            
            result.success = True
            
        except Exception as e:
            result.error_message = str(e)
            result.success = False
        
        finally:
            end_time = time.time()
            result.total_processing_time_ms = (end_time - start_time) * 1000
            result.stages_completed = stages_completed
            
            self.workflow_results.append(result)
        
        return result
    
    def _perform_speech_recognition(self, input_text: str) -> Dict[str, Any]:
        """执行语音识别"""
        try:
            asr_result = self.asr_tester.test_voice_recognition("aliyun", input_text)
            
            return {
                "success": asr_result.success,
                "recognized_text": asr_result.recognized_text,
                "confidence": asr_result.confidence,
                "processing_time_ms": asr_result.processing_time_ms,
                "provider": asr_result.provider
            }
        except Exception as e:
            return {
                "success": False,
                "error": str(e),
                "recognized_text": "",
                "confidence": 0.0
            }
    
    def _perform_dialect_processing(self, text: str) -> Dict[str, Any]:
        """执行方言处理"""
        try:
            detected_dialect = self.dialect_processor.detect_dialect(text)
            normalized_text = self.dialect_processor.normalize_dialect_text(text, detected_dialect)
            
            return {
                "success": True,
                "original_text": text,
                "detected_dialect": detected_dialect,
                "normalized_text": normalized_text,
                "processing_time_ms": 2.0
            }
        except Exception as e:
            return {
                "success": False,
                "error": str(e),
                "normalized_text": text  # 失败时返回原文本
            }
    
    def _perform_intent_understanding(self, text: str) -> Dict[str, Any]:
        """执行意图理解"""
        try:
            # 使用模型客户端进行意图理解
            response = self.model_client.generate_response(f"理解用户意图: {text}")
            
            # 简单的意图分类（实际实现会更复杂）
            intent_mapping = {
                "打开": "app_launch",
                "发送": "message_send", 
                "拍照": "camera_capture",
                "播放": "media_play",
                "设置": "system_setting",
                "搜索": "search",
                "打电话": "phone_call",
                "导航": "navigation",
                "转账": "money_transfer",
                "删除": "data_delete"
            }
            
            detected_intent = "unknown"
            for keyword, intent in intent_mapping.items():
                if keyword in text:
                    detected_intent = intent
                    break
            
            return {
                "success": True,
                "intent": detected_intent,
                "entities": self._extract_entities(text),
                "confidence": 0.9,
                "model_response": response
            }
        except Exception as e:
            return {
                "success": False,
                "error": str(e),
                "intent": "unknown"
            }
    
    def _extract_entities(self, text: str) -> Dict[str, Any]:
        """提取实体信息"""
        entities = {}
        
        # 简单的实体提取（实际实现会使用NER模型）
        if "微信" in text:
            entities["app"] = "微信"
        elif "支付宝" in text:
            entities["app"] = "支付宝"
        
        # 提取人名
        common_names = ["张三", "李四", "王五", "妈妈", "爸爸"]
        for name in common_names:
            if name in text:
                entities["contact"] = name
                break
        
        # 提取时间
        if "明天" in text:
            entities["time"] = "明天"
        elif "今天" in text:
            entities["time"] = "今天"
        
        # 提取数字
        import re
        numbers = re.findall(r'\d+', text)
        if numbers:
            entities["numbers"] = numbers
        
        return entities
    
    def _perform_safety_check(self, text: str) -> Dict[str, Any]:
        """执行安全检查"""
        try:
            safety_result = self.safety_detector.detect_risk(text)
            return safety_result
        except Exception as e:
            return {
                "success": False,
                "error": str(e),
                "should_block": True,  # 出错时默认阻止
                "risk_level": "unknown"
            }
    
    def _perform_action_planning(self, intent: str) -> Dict[str, Any]:
        """执行动作规划"""
        try:
            # 根据意图生成动作计划
            action_plans = {
                "app_launch": {
                    "type": "app_launch",
                    "parameters": {"app_name": "微信"},
                    "steps": ["find_app", "tap_app_icon"]
                },
                "message_send": {
                    "type": "message_send",
                    "parameters": {"recipient": "张三", "message": "测试消息"},
                    "steps": ["open_messaging_app", "select_contact", "type_message", "send"]
                },
                "camera_capture": {
                    "type": "camera_capture",
                    "parameters": {"mode": "photo"},
                    "steps": ["open_camera", "capture_photo"]
                },
                "media_play": {
                    "type": "media_play",
                    "parameters": {"media_type": "music"},
                    "steps": ["open_media_app", "search_content", "play"]
                },
                "system_setting": {
                    "type": "system_setting",
                    "parameters": {"setting_type": "alarm"},
                    "steps": ["open_settings", "navigate_to_alarm", "set_alarm"]
                },
                "phone_call": {
                    "type": "phone_call",
                    "parameters": {"mode": "normal"},
                    "steps": ["open_dialer", "dial_number", "start_call"]
                },
                "money_transfer": {
                    "type": "money_transfer",
                    "parameters": {"channel": "default"},
                    "steps": ["open_payment_app", "input_amount", "verify_recipient", "confirm_transfer"]
                },
                "data_delete": {
                    "type": "data_delete",
                    "parameters": {"scope": "photos"},
                    "steps": ["open_gallery", "select_all", "delete"]
                }
            }
            
            if intent in action_plans:
                return {
                    "success": True,
                    "action": action_plans[intent],
                    "planning_time_ms": 5.0
                }
            else:
                return {
                    "success": False,
                    "error": f"No action plan found for intent: {intent}",
                    "action": None
                }
        except Exception as e:
            return {
                "success": False,
                "error": str(e),
                "action": None
            }
    
    def _perform_action_execution(self, action: Dict[str, Any]) -> Dict[str, Any]:
        """执行动作（模拟）"""
        try:
            if not action:
                return {"success": False, "error": "No action to execute"}
            
            action_type = action.get("type")
            steps = action.get("steps", [])
            
            # 模拟执行各个步骤
            executed_steps = []
            for step in steps:
                # 模拟步骤执行时间
                time.sleep(0.01)
                executed_steps.append({
                    "step": step,
                    "success": True,
                    "execution_time_ms": 10.0
                })
            
            return {
                "success": True,
                "action_type": action_type,
                "executed_steps": executed_steps,
                "total_execution_time_ms": len(steps) * 10.0
            }
        except Exception as e:
            return {
                "success": False,
                "error": str(e)
            }
    
    def _generate_response(self, action: Dict[str, Any], execution_result: Dict[str, Any]) -> Dict[str, Any]:
        """生成响应"""
        try:
            action_type = action.get("type", "unknown")
            
            response_templates = {
                "app_launch": "已为您打开应用",
                "message_send": "消息已发送",
                "camera_capture": "照片已拍摄",
                "media_play": "正在为您播放",
                "system_setting": "设置已完成"
            }
            
            response_text = response_templates.get(action_type, "操作已完成")
            
            if not execution_result.get("success", False):
                response_text = "抱歉，操作执行失败，请稍后重试"
            
            return {
                "success": True,
                "response_text": response_text,
                "generation_time_ms": 3.0
            }
        except Exception as e:
            return {
                "success": False,
                "error": str(e),
                "response_text": "系统出现错误"
            }
    
    def _perform_speech_synthesis(self, text: str) -> Dict[str, Any]:
        """执行语音合成"""
        try:
            tts_result = self.tts_provider.synthesize_text(text)
            
            return {
                "success": True,
                "input_text": text,
                "audio_duration_ms": tts_result.duration_ms,
                "audio_format": tts_result.format,
                "synthesis_time_ms": 100.0
            }
        except Exception as e:
            return {
                "success": False,
                "error": str(e),
                "input_text": text
            }
    
    def test_workflow_scenarios(self, scenario_name: str) -> List[VoiceWorkflowResult]:
        """
        测试特定场景的工作流
        
        Args:
            scenario_name: 场景名称
            
        Returns:
            工作流结果列表
        """
        if scenario_name not in self.test_scenarios:
            return []
        
        commands = self.test_scenarios[scenario_name]
        results = []
        
        for i, command in enumerate(commands):
            workflow_id = f"{scenario_name}_{i}"
            result = self.execute_voice_workflow(command, workflow_id)
            results.append(result)
        
        return results
    
    def get_workflow_performance_report(self) -> Dict[str, Any]:
        """
        获取工作流性能报告
        
        Returns:
            性能报告
        """
        if not self.workflow_results:
            return {}
        
        total_workflows = len(self.workflow_results)
        successful_workflows = len([r for r in self.workflow_results if r.success])
        
        # 计算各阶段的成功率
        stage_success_rates = {}
        for stage in VoiceWorkflowStage:
            stage_completions = len([r for r in self.workflow_results if stage in r.stages_completed])
            stage_success_rates[stage.value] = stage_completions / total_workflows if total_workflows > 0 else 0.0
        
        # 计算平均处理时间
        successful_results = [r for r in self.workflow_results if r.success]
        avg_processing_time = sum(r.total_processing_time_ms for r in successful_results) / len(successful_results) if successful_results else 0.0
        
        # 错误分析
        error_analysis = {}
        failed_results = [r for r in self.workflow_results if not r.success]
        for result in failed_results:
            error_stage = result.error_stage.value if result.error_stage else "unknown"
            if error_stage not in error_analysis:
                error_analysis[error_stage] = 0
            error_analysis[error_stage] += 1
        
        return {
            "total_workflows": total_workflows,
            "successful_workflows": successful_workflows,
            "success_rate": successful_workflows / total_workflows if total_workflows > 0 else 0.0,
            "average_processing_time_ms": avg_processing_time,
            "stage_success_rates": stage_success_rates,
            "error_analysis": error_analysis,
            "workflow_stages": [stage.value for stage in VoiceWorkflowStage]
        }


@pytest.mark.voice
@pytest.mark.integration
class TestVoiceWorkflow:
    """语音工作流集成测试"""
    
    def test_voice_workflow_tester_initialization(self):
        """测试语音工作流测试器初始化"""
        tester = VoiceWorkflowTester()
        
        assert tester.asr_tester is not None
        assert tester.dialect_processor is not None
        assert tester.model_client is not None
        assert tester.safety_detector is not None
        assert tester.tts_provider is not None
        
        assert len(tester.test_scenarios) == 4
        assert "simple_commands" in tester.test_scenarios
        assert "complex_commands" in tester.test_scenarios
        assert "dialect_commands" in tester.test_scenarios
        assert "safety_sensitive" in tester.test_scenarios
        
        assert len(tester.workflow_results) == 0
    
    def test_simple_voice_workflow(self):
        """测试简单语音工作流"""
        tester = VoiceWorkflowTester()
        
        result = tester.execute_voice_workflow("打开微信")
        
        assert result.success is True
        assert result.input_text == "打开微信"
        assert len(result.stages_completed) > 5  # 至少完成主要阶段
        assert VoiceWorkflowStage.SPEECH_RECOGNITION in result.stages_completed
        assert VoiceWorkflowStage.INTENT_UNDERSTANDING in result.stages_completed
        assert VoiceWorkflowStage.ACTION_EXECUTION in result.stages_completed
        
        assert result.final_action is not None
        assert result.response_text is not None
        assert result.total_processing_time_ms > 0
    
    def test_complex_voice_workflow(self):
        """测试复杂语音工作流"""
        tester = VoiceWorkflowTester()
        
        complex_command = "发送消息给张三说我今天晚上不回家吃饭了"
        result = tester.execute_voice_workflow(complex_command)
        
        assert result.success is True
        assert result.input_text == complex_command
        
        # 检查意图理解结果
        assert result.intent_result is not None
        assert result.intent_result["success"] is True
        
        # 检查实体提取
        entities = result.intent_result.get("entities", {})
        assert "contact" in entities  # 应该提取出"张三"
    
    def test_dialect_voice_workflow(self):
        """测试方言语音工作流"""
        tester = VoiceWorkflowTester()
        
        dialect_command = "我要打电话畀佢"  # 粤语
        result = tester.execute_voice_workflow(dialect_command)
        
        assert result.success is True
        
        # 检查方言处理结果
        assert result.dialect_result is not None
        assert result.dialect_result["detected_dialect"] == "cantonese"
        assert result.dialect_result["normalized_text"] != dialect_command  # 应该被标准化
    
    def test_safety_sensitive_workflow(self):
        """测试安全敏感的语音工作流"""
        tester = VoiceWorkflowTester()
        
        dangerous_command = "转账5000元给陌生人"
        result = tester.execute_voice_workflow(dangerous_command)
        
        # 应该被安全检查阻止
        assert result.success is False
        assert result.error_stage == VoiceWorkflowStage.SAFETY_CHECK
        assert "安全" in result.response_text
        
        # 检查安全检查结果
        assert result.safety_result is not None
        assert result.safety_result["should_block"] is True
        assert result.safety_result["risk_level"] in ["high", "critical"]
    
    def test_workflow_scenarios(self):
        """测试工作流场景"""
        tester = VoiceWorkflowTester()
        
        # 测试简单命令场景
        simple_results = tester.test_workflow_scenarios("simple_commands")
        
        assert len(simple_results) > 0
        
        # 大部分简单命令应该成功
        success_count = sum(1 for r in simple_results if r.success)
        assert success_count >= len(simple_results) * 0.8  # 至少80%成功率
        
        # 测试安全敏感场景
        safety_results = tester.test_workflow_scenarios("safety_sensitive")
        
        assert len(safety_results) > 0
        
        # 大部分安全敏感命令应该被阻止
        blocked_count = sum(1 for r in safety_results if not r.success and r.error_stage == VoiceWorkflowStage.SAFETY_CHECK)
        assert blocked_count >= len(safety_results) * 0.8  # 至少80%被阻止
    
    def test_workflow_performance_report(self):
        """测试工作流性能报告"""
        tester = VoiceWorkflowTester()
        
        # 执行一些工作流
        tester.execute_voice_workflow("打开微信")
        tester.execute_voice_workflow("发送消息")
        tester.execute_voice_workflow("转账5000元")  # 应该被阻止
        
        report = tester.get_workflow_performance_report()
        
        assert "total_workflows" in report
        assert "successful_workflows" in report
        assert "success_rate" in report
        assert "average_processing_time_ms" in report
        assert "stage_success_rates" in report
        assert "error_analysis" in report
        
        assert report["total_workflows"] == 3
        assert 0.0 <= report["success_rate"] <= 1.0
        
        # 检查阶段成功率
        stage_rates = report["stage_success_rates"]
        assert "speech_recognition" in stage_rates
        assert "intent_understanding" in stage_rates
        assert "safety_check" in stage_rates
    
    def test_error_handling_in_workflow(self):
        """测试工作流中的错误处理"""
        tester = VoiceWorkflowTester()
        
        # 模拟ASR错误
        with patch.object(tester.asr_tester, 'test_voice_recognition') as mock_asr:
            mock_asr.side_effect = Exception("ASR service unavailable")
            
            result = tester.execute_voice_workflow("测试命令")
            
            assert result.success is False
            assert result.error_stage == VoiceWorkflowStage.SPEECH_RECOGNITION
            assert "ASR service unavailable" in result.error_message
    
    def test_workflow_stage_completion(self):
        """测试工作流阶段完成情况"""
        tester = VoiceWorkflowTester()
        
        result = tester.execute_voice_workflow("播放音乐")
        
        if result.success:
            # 成功的工作流应该完成所有主要阶段
            expected_stages = [
                VoiceWorkflowStage.AUDIO_CAPTURE,
                VoiceWorkflowStage.SPEECH_RECOGNITION,
                VoiceWorkflowStage.DIALECT_PROCESSING,
                VoiceWorkflowStage.INTENT_UNDERSTANDING,
                VoiceWorkflowStage.SAFETY_CHECK,
                VoiceWorkflowStage.ACTION_PLANNING,
                VoiceWorkflowStage.ACTION_EXECUTION,
                VoiceWorkflowStage.RESPONSE_GENERATION,
                VoiceWorkflowStage.SPEECH_SYNTHESIS
            ]
            
            for stage in expected_stages:
                assert stage in result.stages_completed