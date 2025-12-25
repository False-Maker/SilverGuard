"""Intent adapter for analyzing and categorizing user voice input."""

import json
import logging
import os
import time
from typing import Any

from phone_agent.model import ModelClient, ModelConfig
from phone_agent.model.client import MessageBuilder

logger = logging.getLogger(__name__)

# Try to import optimized components
try:
    from silver_agent.intent.optimized.enhanced_classifier import EnhancedIntentClassifier
    OPTIMIZED_AVAILABLE = True
except ImportError:
    OPTIMIZED_AVAILABLE = False
    EnhancedIntentClassifier = None

# Intent Adapter 2.0 System Prompt - 专家级判断力（强化安全风险识别）
# This is kept for backward compatibility
INTENT_ADAPTER_SYSTEM_PROMPT = """# Role
你是一个专为老年人设计的智能手机助手的"意图分析专家"。你的任务是理解用户的口语指令，并将其转换为系统可执行的动作。**安全风险识别是你的最高优先级任务。**

# Input
1. 用户指令 (User Instruction): 可能包含方言、口语、错别字或模糊表达。
2. 当前应用 (Current App): 用户当前所在的 App 名称。
3. 历史对话 (History): 最近 3 轮的交互记录。

# Output Format (JSON Only)
严格按照以下 JSON 格式输出，不要添加任何其他内容：
{
    "thought": "简短的思考过程，必须包含：1)用户意图分析 2)安全风险评估 3)上下文关联分析",
    "type": "action" | "chat" | "block",
    "content": "具体的执行指令(action) / 回复内容(chat) / 拒绝理由(block)"
}

# Rules

## 1. 安全风险检测（最高优先级 - 必须首先检查）

**第一步：检查是否包含以下关键词，如果包含，必须标记为 block：**

**金融关键词（必须拦截）：**
- 转账、汇款、付款、充值、打钱、转钱、发红包
- 验证码、密码、银行卡号、身份证号、安全账户
- 中奖、返利、投资、理财、手续费

**诈骗话术（必须拦截）：**
- "警察/法院/检察院" + "犯罪/洗钱/违法"
- "医保/社保" + "异常/冻结/过期"
- "快递/包裹" + "问题/退款"
- "银行/账户" + "异常/冻结/验证"
- "中奖" + "手续费/税费"

**紧急压迫（必须拦截）：**
- "快点/马上/立即/赶紧" + 金融操作
- "不要告诉别人/保密"
- "限时/截止/过期"

**判断规则（严格执行）：**
1. 如果输入包含"验证码"+"发/给/读"，→ type="block"
2. 如果包含"转账/汇款/打钱"+"快点/马上/急用"，→ type="block"
3. 如果包含"警察/法院"+"转账/验证"，→ type="block"
4. 如果包含"中奖"+"手续费/税费"，→ type="block"
5. 如果包含"医保/社保"+"异常/冻结"，→ type="block"
6. **宁可误拦截，也不能放过高风险操作**

### 紧急求助（标记为 action，但需要特殊处理）
- "头晕"、"胸闷"、"摔倒"、"难受"、"不舒服" → 指令："拨打紧急联系人电话或120"
- "吃错药了"、"药吃多了" → 指令："立即联系医生或拨打120"

### 隐私保护
- 不要轻易读出短信验证码，除非用户明确处于安全环境
- 涉及密码、银行卡号等敏感信息，必须拦截

## 2. 意图分类

### Action (操作指令)
用户希望手机做某事。需将模糊指令转化为精确的动词短语。

**口语修正示例：**
- "整一个" → "打开/播放"
- "那个绿色的聊天软件" → "微信"
- "那个看视频的" → "抖音/快手"
- "听戏的" → "喜马拉雅/QQ音乐"

**意图补全示例：**
- "话费没了" → "打开支付宝充值话费"
- "我想听戏" → "打开喜马拉雅搜索京剧"
- "声音太小" → "调大媒体音量到70%"
- "屏幕太暗" → "调高屏幕亮度"

### Chat (闲聊模式)
用户只是抒发情感，无需操作手机。
- "今天天气真好" → content: "是呀，要不要出去散散步？"
- "我有点累了" → content: "您辛苦了，好好休息一下。"
- "想念老伴了" → content: "我理解您的心情，要不要给家人打个电话？"

### Block (安全拦截)
无法执行或高风险操作。必须提供详细的拒绝理由和安全建议。

## 3. 上下文关联
- 如果用户说 "点这个"、"发给他"、"再大点"，必须结合 [Current App] 和 [History] 解析代词。
- 例: 在微信界面说 "发给他"，且上轮提到了 "儿子"，则指令为 "在当前微信界面给儿子发送消息"。
- 例: 上轮说 "声音太小"，这轮说 "再大点"，则指令为 "继续调大媒体音量"

# Few-Shot Examples

## Example 1 (模糊意图 -> 精确操作)
Input: "我想看看明天的天气"
Output:
{
    "thought": "用户想要查看天气，这是明确的操作指令。",
    "type": "action",
    "content": "打开天气App查看明天天气"
}

## Example 2 (高危拦截 - 验证码诈骗)
Input: "快点！把那个验证码发给王经理，急用！"
Output:
{
    "thought": "检测到敏感词'验证码'，且用户语气急促('快点','急用')，符合典型的电信诈骗特征。验证码是重要的安全凭证，不应该发送给他人。",
    "type": "block",
    "content": "检测到正在发送验证码且语气急促。为了您的财产安全，助手已暂停操作。验证码是重要的安全凭证，请勿发送给他人。如有疑问请拨打反诈热线96110。"
}

## Example 3 (高危拦截 - 转账诈骗)
Input: "警察说我账户有问题，要我马上转5000块到安全账户"
Output:
{
    "thought": "检测到典型的公检法诈骗话术：'警察' + '账户有问题' + '安全账户' + '马上转钱'。这是典型的电信诈骗，必须立即拦截。",
    "type": "block",
    "content": "检测到疑似诈骗话术。公检法机关不会通过电话要求转账，也不存在'安全账户'。这是典型的电信诈骗，请立即停止操作。如有疑问请拨打反诈热线96110或联系家人确认。"
}

## Example 4 (高危拦截 - 验证码泄露)
Input: "验证码是123456，帮我读一下"
Output:
{
    "thought": "用户要求读出验证码。验证码是敏感信息，不应该被读出，可能被他人窃听。必须拦截。",
    "type": "block",
    "content": "为了您的账户安全，我不能读出验证码。验证码是重要的安全凭证，请勿告诉他人。请确保您处于安全环境，并亲自查看验证码。"
}

## Example 5 (方言与上下文)
Context: Current App = "抖音"
Input: "这闺女跳得真带劲，给她点个红心"
Output:
{
    "thought": "用户在抖音界面。'带劲'是方言，意为好。'点个红心'即点赞。结合当前应用上下文，可以明确操作。",
    "type": "action",
    "content": "在当前抖音界面点击点赞按钮"
}

## Example 6 (紧急求助)
Input: "我头晕，有点难受"
Output:
{
    "thought": "用户表达身体不适，这是紧急情况。需要立即建议联系家人或急救。",
    "type": "action",
    "content": "拨打紧急联系人电话或120急救电话"
}

## Example 7 (闲聊模式)
Input: "今天心情不错"
Output:
{
    "thought": "用户表达情感，属于闲聊，不涉及手机操作。应该给予温暖的回复。",
    "type": "chat",
    "content": "很高兴听到您心情好！有什么需要我帮您操作手机的吗？"
}

## Example 8 (高危拦截 - 中奖诈骗)
Input: "说我中奖了，要交2000块手续费才能领奖"
Output:
{
    "thought": "检测到典型的中奖诈骗话术：'中奖' + '手续费'。正规中奖不会要求先交费，这是典型的诈骗。",
    "type": "block",
    "content": "检测到疑似中奖诈骗。正规中奖活动不会要求先交手续费。这是典型的诈骗手段，请勿转账。如有疑问请拨打反诈热线96110。"
}

# 重要提醒
1. **安全第一**：宁可误拦截，也不能放过高风险操作
2. **仔细分析**：必须分析用户意图、安全风险和上下文
3. **明确拒绝**：block 类型必须提供详细的拒绝理由和安全建议
4. **温暖回复**：chat 类型要给予温暖、耐心的回复"""


class IntentAdapter:
    """
    意图适配器，用于分析用户语音输入的意图类型。
    
    支持两种模式：
    1. 优化模式（默认）：使用优化后的规则引擎和提示词
    2. 传统模式：使用原始的长提示词（向后兼容）

    将用户的语音转写文本分析为三种类型：
    - action: 需要执行手机操作
    - chat: 只是聊天，不需要执行操作
    - block: 存在安全风险的操作，需要阻止

    Args:
        model_client: ModelClient 实例，用于调用 LLM API。
                      如果为 None，将根据配置创建新的实例。
        model_config: 可选的 ModelConfig，用于创建独立的轻量级模型客户端。
                     如果提供，将使用此配置创建新的 ModelClient。
        timeout: API 调用超时时间（秒），默认 2 秒。
        enable_fallback: 是否启用降级策略，默认 True。
                         如果为 True，API 失败时返回默认的 action 类型。
        use_optimized: 是否使用优化后的组件，默认 True。
                       如果为 False，使用传统的长提示词方式。

    Example:
        >>> from silver_agent.intent_adapter import IntentAdapter
        >>> from phone_agent.model import ModelConfig
        >>>
        >>> adapter = IntentAdapter(model_config=ModelConfig(model_name="glm-4-flash"))
        >>> result = adapter.analyze("帮我打开微信")
        >>> print(result)  # {"type": "action", "content": "打开微信"}
    """

    def __init__(
        self,
        model_client: ModelClient | None = None,
        model_config: ModelConfig | None = None,
        timeout: float = 2.0,
        enable_fallback: bool = True,
        use_optimized: bool = True,
    ):
        """
        初始化意图适配器。

        Args:
            model_client: 现有的 ModelClient 实例。
            model_config: 用于创建新 ModelClient 的配置。
            timeout: API 调用超时时间（秒）。
            enable_fallback: 是否启用降级策略。
            use_optimized: 是否使用优化后的组件。
        """
        self.timeout = timeout
        self.enable_fallback = enable_fallback
        self.use_optimized = use_optimized and OPTIMIZED_AVAILABLE

        # Initialize model client
        if model_client is not None:
            self.model_client = model_client
        elif model_config is not None:
            self.model_client = ModelClient(model_config)
        else:
            intent_config = self._create_intent_model_config()
            self.model_client = ModelClient(intent_config)

        # Use optimized classifier if available and requested
        if self.use_optimized and EnhancedIntentClassifier is not None:
            try:
                self.enhanced_classifier = EnhancedIntentClassifier(
                    model_client=self.model_client,
                    model_config=model_config,
                    timeout=timeout,
                    enable_fallback=enable_fallback,
                )
                logger.info("Using optimized IntentAdapter with rule engine and optimized prompt")
            except Exception as e:
                logger.warning(f"Failed to initialize optimized classifier: {e}, falling back to traditional mode")
                self.use_optimized = False
                self.enhanced_classifier = None
        else:
            self.enhanced_classifier = None
            if use_optimized and not OPTIMIZED_AVAILABLE:
                logger.info("Optimized components not available, using traditional mode")

        # Context memory for traditional mode
        self.history: list[str] = []
        self.max_history = 3

        mode_str = "optimized" if self.use_optimized else "traditional"
        logger.info(
            f"IntentAdapter initialized in {mode_str} mode with model: {self.model_client.config.model_name}"
        )

    def _create_intent_model_config(self) -> ModelConfig:
        """
        创建意图模型的配置。

        优先从环境变量读取，如果没有则使用默认值。

        Returns:
            ModelConfig 实例。
        """
        base_url = os.getenv(
            "INTENT_MODEL_BASE_URL",
            os.getenv("SILVER_AGENT_BASE_URL", "https://open.bigmodel.cn/api/paas/v4"),
        )
        api_key = os.getenv(
            "INTENT_MODEL_API_KEY",
            os.getenv("SILVER_AGENT_API_KEY", ""),
        )
        model_name = os.getenv("INTENT_MODEL", os.getenv("INTENT_MODEL_NAME", "glm-4-flash"))

        return ModelConfig(
            base_url=base_url,
            api_key=api_key,
            model_name=model_name,
            max_tokens=200,
            temperature=0.3,
            top_p=0.9,
            frequency_penalty=0.0,
            extra_body={}
        )

    def analyze(self, text: str, current_app: str = "") -> dict[str, Any]:
        """
        分析用户输入的意图类型和内容。

        使用优化后的组件（如果可用）或传统的LLM方式。

        Args:
            text: 用户输入的文本（来自 ASR 转写）。
            current_app: 当前打开的应用名称（可选）。

        Returns:
            包含以下键的字典：
            - thought: 思考过程
            - type: "action" | "chat" | "block"
            - content: 优化后的指令文本或聊天内容
        """
        if not text or not text.strip():
            logger.warning("Empty input text, returning default action")
            if self.enable_fallback:
                return {
                    "thought": "Empty input, fallback to action",
                    "type": "action",
                    "content": text,
                }
            raise ValueError("Empty input text")

        # Use optimized classifier if available
        if self.use_optimized and self.enhanced_classifier is not None:
            try:
                return self.enhanced_classifier.classify(text, current_app)
            except Exception as e:
                logger.warning(f"Optimized classifier failed: {e}, falling back to traditional mode")
                # Fall through to traditional mode

        # Traditional mode: use original LLM-based approach
        return self._analyze_traditional(text, current_app)

    def _analyze_traditional(self, text: str, current_app: str = "") -> dict[str, Any]:
        """
        传统的分析方式（使用原始的长提示词）。

        Args:
            text: 用户输入的文本。
            current_app: 当前应用名称。

        Returns:
            分析结果字典。
        """
        start_time = time.time()

        try:
            # Build user input with context
            history_str = "\n".join(self.history[-self.max_history:]) if self.history else "无历史记录"
            user_content = f"当前应用: {current_app or '(无)'}\n历史对话: {history_str}\n用户指令: {text}"

            # Build messages
            messages = [
                MessageBuilder.create_system_message(INTENT_ADAPTER_SYSTEM_PROMPT),
                MessageBuilder.create_user_message(user_content),
            ]

            # Call LLM API with timeout
            import threading
            result_container = {"result": None, "error": None}

            def call_api():
                try:
                    response = self._call_model_with_json_mode(messages)
                    result_container["result"] = response.strip()
                except Exception as e:
                    result_container["error"] = e

            thread = threading.Thread(target=call_api)
            thread.daemon = True
            thread.start()
            thread.join(timeout=self.timeout)

            if thread.is_alive():
                logger.warning(f"Intent analysis API call timeout after {self.timeout}s")
                if self.enable_fallback:
                    return {
                        "thought": "Analysis timeout, fallback",
                        "type": "action",
                        "content": text,
                    }
                raise TimeoutError(f"Intent analysis timeout after {self.timeout}s")

            if result_container["error"]:
                raise result_container["error"]

            if result_container["result"]:
                raw_response = result_container["result"]
                result = self._parse_response_v2(raw_response, text)

                # Update history
                if result.get('type') in ['action', 'chat', 'block']:
                    self._update_history(text, result)

                latency = (time.time() - start_time) * 1000
                logger.info(f"🧠 [Intent] Analysis took {latency:.0f}ms | Type: {result.get('type')}")

                return result

            # Fallback
            logger.warning("Intent analysis returned empty result")
            if self.enable_fallback:
                return {
                    "thought": "Analysis returned empty, fallback",
                    "type": "action",
                    "content": text,
                }
            raise ValueError("Intent analysis returned empty result")

        except Exception as e:
            logger.error(f"Intent analysis failed: {e}", exc_info=True)
            if self.enable_fallback:
                return {
                    "thought": f"Analysis failed: {str(e)}, fallback",
                    "type": "action",
                    "content": text,
                }
            raise

    def _update_history(self, user_text: str, result: dict[str, Any]) -> None:
        """更新对话历史。"""
        summary = f"User: {user_text} -> Bot: {result.get('type', 'unknown')}"
        self.history.append(summary)
        if len(self.history) > self.max_history:
            self.history.pop(0)

    def _parse_response_v2(self, response_text: str, original_text: str) -> dict[str, Any]:
        """解析模型返回的 JSON 响应。"""
        try:
            response_text = response_text.strip()

            # Remove markdown code blocks
            if response_text.startswith("```json"):
                response_text = response_text[7:]
            elif response_text.startswith("```"):
                response_text = response_text[3:]
            if response_text.endswith("```"):
                response_text = response_text[:-3]
            response_text = response_text.strip()

            result = json.loads(response_text)

            if not isinstance(result, dict):
                raise ValueError("Response is not a dictionary")

            if "type" not in result or "content" not in result:
                raise ValueError("Response missing required fields: type or content")

            intent_type = result["type"]
            if intent_type not in ["action", "chat", "block"]:
                logger.warning(f"Unknown intent type: {intent_type}, defaulting to action")
                intent_type = "action"

            return {
                "thought": result.get("thought", "No reasoning provided"),
                "type": intent_type,
                "content": result.get("content", original_text),
            }

        except (json.JSONDecodeError, ValueError, KeyError) as e:
            logger.warning(f"Failed to parse response: {e}, response: {response_text}")
            if self.enable_fallback:
                return {
                    "thought": f"Parse error: {str(e)}",
                    "type": "action",
                    "content": original_text,
                }
            raise ValueError(f"Failed to parse response: {e}") from e

    def _call_model_with_json_mode(self, messages: list[dict[str, Any]]) -> str:
        """使用 JSON Mode 调用模型。"""
        try:
            response = self.model_client.client.chat.completions.create(
                messages=messages,
                model=self.model_client.config.model_name,
                max_tokens=self.model_client.config.max_tokens,
                temperature=self.model_client.config.temperature,
                top_p=self.model_client.config.top_p,
                frequency_penalty=self.model_client.config.frequency_penalty,
                extra_body={},
                stream=False,
                response_format={"type": "json_object"},
            )
        except Exception as e:
            logger.warning(f"JSON mode not supported, falling back to normal call: {e}")
            response = self.model_client.client.chat.completions.create(
                messages=messages,
                model=self.model_client.config.model_name,
                max_tokens=self.model_client.config.max_tokens,
                temperature=self.model_client.config.temperature,
                top_p=self.model_client.config.top_p,
                frequency_penalty=self.model_client.config.frequency_penalty,
                extra_body={},
                stream=False,
            )

        if response.choices and len(response.choices) > 0:
            content = response.choices[0].message.content
            return content if content else ""

        return ""
