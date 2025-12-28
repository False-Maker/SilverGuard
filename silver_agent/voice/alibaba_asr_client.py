"""Alibaba Cloud ASR client for Silver Agent."""

import asyncio
import base64
import hashlib
import hmac
import json
import logging
import time
import uuid
from datetime import datetime, timedelta
from typing import Any, Callable, Dict, Optional
from urllib.parse import quote, urlencode
from urllib.request import Request, urlopen

logger = logging.getLogger(__name__)


class AlibabaASRException(Exception):
    """Alibaba ASR specific exception."""
    pass


class TokenManager:
    """Manages Alibaba Cloud access tokens."""
    
    def __init__(self, config):
        self.config = config
        # Token将通过AccessKey动态获取，不使用预设Token
        self.token = None
        self.token_expire_time = None
        
    async def get_token(self) -> str:
        """Get valid access token."""
        # 1. 检查是否有有效的缓存Token
        if self.token and self.token_expire_time and datetime.now() < self.token_expire_time:
            logger.info("使用缓存Token")
            return self.token
            
        # 2. 始终通过AccessKey和AppKey自动获取Token
        logger.info("通过AccessKey自动获取新Token")
        return await self._refresh_token()
    
    async def _refresh_token(self) -> str:
        """Refresh access token from Alibaba Cloud."""
        try:
            import requests
            import uuid
            from urllib.parse import quote
            
            # 构建请求参数
            timestamp = datetime.utcnow().strftime('%Y-%m-%dT%H:%M:%SZ')
            nonce = str(uuid.uuid4())
            
            # 获取region，从endpoint或config中获取
            region = getattr(self.config, 'region', None) or getattr(self.config, 'endpoint', 'cn-shanghai')
            
            params = {
                'AccessKeyId': self.config.access_key_id,
                'Action': 'CreateToken',
                'Format': 'JSON',
                'RegionId': region,
                'SignatureMethod': 'HMAC-SHA1',
                'SignatureNonce': nonce,
                'SignatureVersion': '1.0',
                'Timestamp': timestamp,
                'Version': '2019-02-28'
            }
            
            # 生成签名
            signature = self._generate_signature(params)
            params['Signature'] = signature
            
            # 构建请求URL
            url = f"https://nls-meta.{region}.aliyuncs.com/"
            
            # 发送GET请求
            response = requests.get(
                url,
                params=params,
                timeout=self.config.connection_timeout
            )
            
            if response.status_code == 200:
                result = response.json()
                if 'Token' in result and 'Id' in result['Token']:
                    self.token = result['Token']['Id']
                    # Token有效期24小时，提前1小时刷新
                    self.token_expire_time = datetime.now() + timedelta(hours=23)
                    logger.info("阿里云ASR Token刷新成功")
                    return self.token
                else:
                    # 检查是否是权限错误
                    err_code = result.get('ErrCode', '') or result.get('Code', '')
                    err_msg = result.get('ErrMsg', '') or result.get('Message', '')
                    
                    if err_code == '40020503' or 'No permission' in str(err_msg):
                        detailed_error = (
                            f"❌ 阿里云 NLS 权限错误 (错误码: {err_code})\n"
                            f"错误信息: {err_msg}\n\n"
                            "🔧 解决步骤：\n"
                            "1. 登录阿里云控制台：https://ram.console.aliyun.com/\n"
                            "2. 开通智能语音交互（NLS）服务：https://nls-portal.console.aliyun.com/\n"
                            "3. 如果是子账户，需要主账户授权：\n"
                            "   - 进入 RAM 控制台 -> 用户 -> 选择你的账户\n"
                            "   - 点击'添加权限' -> 搜索 'AliyunNLSFullAccess'\n"
                            "   - 授予该权限策略\n"
                            "4. 如果是主账户，确认已开通 NLS 服务并检查账户状态\n"
                            "5. 确认 AccessKey 和 AccessKeySecret 是否正确\n\n"
                            "📖 参考文档：\n"
                            "   - NLS 服务开通：https://help.aliyun.com/product/30413.html\n"
                            "   - RAM 权限配置：https://help.aliyun.com/product/28625.html"
                        )
                        logger.error(detailed_error)
                        raise AlibabaASRException(detailed_error)
                    elif 'InvalidAccessKeyId' in err_code or 'NotFound' in err_code or 'access key is not found' in str(err_msg).lower():
                        detailed_error = (
                            f"❌ AccessKey ID 无效或不存在 (错误码: {err_code})\n"
                            f"错误信息: {err_msg}\n\n"
                            "🔧 解决步骤：\n"
                            "1. 检查 .env 文件中的 AccessKey ID 是否正确\n"
                            "2. 登录阿里云控制台：https://ram.console.aliyun.com/\n"
                            "3. 进入 '访问密钥' 页面，确认 AccessKey ID 是否存在\n"
                            "4. 如果 AccessKey 已被删除，需要创建新的 AccessKey\n"
                            "5. 确认 AccessKey ID 和 AccessKeySecret 是否匹配\n\n"
                            f"💡 当前使用的 AccessKey ID: {self.config.access_key_id[:8]}...\n"
                            "   请确认这个 AccessKey 在阿里云控制台中存在且有效"
                        )
                        logger.error(detailed_error)
                        raise AlibabaASRException(detailed_error)
                    else:
                        logger.warning(f"Token响应格式异常: {result}")
            else:
                # 尝试解析错误响应
                try:
                    error_result = response.json()
                    err_code = error_result.get('Code', '')
                    err_msg = error_result.get('Message', '')
                    
                    if 'InvalidAccessKeyId' in err_code or 'NotFound' in err_code:
                        detailed_error = (
                            f"❌ AccessKey ID 无效或不存在 (HTTP {response.status_code})\n"
                            f"错误码: {err_code}\n"
                            f"错误信息: {err_msg}\n\n"
                            "🔧 解决步骤：\n"
                            "1. 检查 .env 文件中的 AccessKey ID 是否正确\n"
                            "2. 登录阿里云控制台：https://ram.console.aliyun.com/\n"
                            "3. 进入 '访问密钥' 页面，确认 AccessKey ID 是否存在\n"
                            "4. 如果 AccessKey 已被删除，需要创建新的 AccessKey\n"
                            "5. 确认 AccessKey ID 和 AccessKeySecret 是否匹配\n\n"
                            f"💡 当前使用的 AccessKey ID: {self.config.access_key_id[:8]}...\n"
                            "   请确认这个 AccessKey 在阿里云控制台中存在且有效"
                        )
                        logger.error(detailed_error)
                        raise AlibabaASRException(detailed_error)
                    else:
                        logger.warning(f"Token获取失败: HTTP {response.status_code} - {response.text}")
                except Exception:
                    logger.warning(f"Token获取失败: HTTP {response.status_code} - {response.text}")
            
            # 如果所有方式都失败，提供详细的错误信息
            error_msg = (
                "无法获取有效的阿里云ASR Token。可能的原因：\n"
                "1. AccessKey或AccessKeySecret配置错误\n"
                "2. 阿里云账户权限不足（需要 NLS 服务权限）\n"
                "3. 网络连接问题\n"
                "4. 阿里云API变更\n"
                "请检查配置并确保阿里云账户有NLS服务权限"
            )
            raise AlibabaASRException(error_msg)
                
        except Exception as e:
            logger.error(f"Token刷新失败: {e}")
            if "Token刷新失败" in str(e):
                raise e
            else:
                raise AlibabaASRException(f"Token刷新过程中发生错误: {e}")
    
    def _generate_signature(self, params: dict) -> str:
        """Generate request signature for Alibaba Cloud API."""
        from urllib.parse import quote
        
        # 1. 排序参数
        sorted_params = sorted(params.items())
        
        # 2. 构建查询字符串
        query_string = '&'.join([f"{quote(str(k), safe='')}={quote(str(v), safe='')}" for k, v in sorted_params])
        
        # 3. 构建待签名字符串
        string_to_sign = f"GET&{quote('/', safe='')}&{quote(query_string, safe='')}"
        
        # 4. 计算签名
        signing_key = f"{self.config.access_key_secret}&"
        signature = base64.b64encode(
            hmac.new(signing_key.encode(), string_to_sign.encode(), hashlib.sha1).digest()
        ).decode()
        
        return signature
    



class AlibabaASRClient:
    """
    旧版基于手写 WebSocket 协议的客户端已不再推荐使用。
    为保持向后兼容，保留类定义，但内部行为不再实现。
    """

    def __init__(self, config):
        raise AlibabaASRException(
            "AlibabaASRClient 已弃用，请使用基于官方 SDK 的 AliyunNlsSDKClient。"
        )


class AliyunNlsSDKClient:
    """
    使用阿里云官方 Python SDK (nls.NlsSpeechTranscriber) 的 ASR 客户端。

    文档参考：
    https://help.aliyun.com/zh/isi/developer-reference/sdk-for-python-2
    """
    
    def __init__(self, config):
        self.config = config
        self.token_manager = TokenManager(config)
        self._last_request_time = 0  # 用于请求频率控制

        # 尝试导入官方 SDK
        try:
            import nls  # type: ignore
        except ImportError as e:
            raise ImportError(
                "未安装阿里云智能语音交互 Python SDK (nls)。\n"
                "请参考官方文档下载 SDK，并在 SDK 根目录执行：\n"
                "  python -m pip install -r requirements.txt\n"
                "  python -m pip install .\n"
                "文档链接：https://help.aliyun.com/zh/isi/developer-reference/sdk-for-python-2"
            ) from e

        self._nls = nls  # 保存模块引用

    def _get_token_sync(self) -> str:
        """同步获取访问 Token，复用已有的 TokenManager 逻辑。"""
        try:
            loop = asyncio.get_event_loop()
            if loop.is_running():
                future = asyncio.run_coroutine_threadsafe(
                    self.token_manager.get_token(), loop
                )
                return future.result(timeout=getattr(self.config, "read_timeout", 60))
            else:
                return loop.run_until_complete(self.token_manager.get_token())
        except RuntimeError:
            # 没有事件循环，创建新的
            return asyncio.run(self.token_manager.get_token())

    def recognize_stream(self, audio_data: bytes) -> str:
        """
        使用官方 SDK 进行一次性流式识别。

        Args:
            audio_data: PCM 原始音频数据（16kHz, 16-bit, 单声道）。

        Returns:
            识别出的文本。
        """
        if not audio_data:
            raise AlibabaASRException("音频数据为空")

        # 请求频率控制：如果距离上次请求不足 0.5 秒，等待一下
        current_time = time.time()
        time_since_last = current_time - self._last_request_time
        if time_since_last < 0.5:
            wait_time = 0.5 - time_since_last
            logger.debug(f"请求频率控制：等待 {wait_time:.2f} 秒")
            time.sleep(wait_time)
        self._last_request_time = time.time()

        token = self._get_token_sync()

        # 回调结果容器
        result_holder: Dict[str, Optional[str]] = {"text": None, "error": None}

        def on_result_changed(message, *args):
            """接收识别结果回调（中间结果）"""
            try:
                if isinstance(message, str):
                    data = json.loads(message)
                else:
                    data = message
                
                # print(f"[ASR DEBUG] 📝 on_result_changed 回调被触发！")
                # print(f"[ASR DEBUG]   消息: {message}")
                
                # 提取识别结果文本
                payload = data.get("payload", {})
                
                # 阿里云 SDK 的识别结果在 payload.result 中
                # on_result_changed 用于接收中间结果
                index = payload.get("index", 0)
                result_text = payload.get("result", "")
                
                # 保存识别结果（中间结果）
                if result_text:
                    result_holder["text"] = result_text
                # print(f"[ASR DEBUG] ✅ on_result_changed 收到识别结果 (index={index}): {result_text}")
                # logger.info(f"Aliyun NLS 识别结果 (index={index}): {result_text}")
            except Exception as e:  # noqa: BLE001
                # print(f"[ASR DEBUG] ❌ 解析 on_result_changed 回调失败: {e}, 原始消息: {message}")
                logger.error(f"解析 on_result_changed 回调失败: {e}, 原始消息: {message}")

        def on_completed(message, *args):
            """识别完成回调"""
            try:
                # print(f"[ASR DEBUG] 📝 on_completed 回调被触发！")
                # print(f"[ASR DEBUG]   消息: {message}")
                # print(f"[ASR DEBUG]   args: {args}")
                if isinstance(message, str):
                    data = json.loads(message)
                else:
                    data = message
                
                # 尝试从 completed 消息中获取最终结果
                payload = data.get("payload", {})
                text = payload.get("result") or payload.get("final_result") or ""
                
                # 如果 on_result_changed 还没有设置文本，尝试从 on_completed 获取
                if text and not result_holder["text"]:
                    result_holder["text"] = text
                    # print(f"[ASR DEBUG] ✅ 从 on_completed 获取识别结果: {text}")
                    logger.info(f"Aliyun NLS 识别完成（从 on_completed）: {text}")
                elif result_holder["text"]:
                    # print(f"[ASR DEBUG] ✅ 识别完成，已收到识别结果: {result_holder['text']}")
                    pass
                else:
                    # print(f"[ASR DEBUG] ⚠️  识别完成，但未收到识别文本")
                    pass
            except Exception as e:  # noqa: BLE001
                # print(f"[ASR DEBUG] ❌ 解析 on_completed 回调失败: {e}, 原始消息: {message}")
                logger.error(f"解析 on_completed 回调失败: {e}, 原始消息: {message}")

        def on_error(message, *args):
            error_str = str(message)
            # print(f"[ASR DEBUG] ⚠️  on_error 回调被触发！")
            # print(f"[ASR DEBUG]   错误消息: {message}")
            # print(f"[ASR DEBUG]   args: {args}")
            result_holder["error"] = error_str
            logger.error(f"Aliyun NLS 识别错误: {message}")
            
            # 如果是 TOO_MANY_REQUESTS 错误，提供更详细的提示
            if "TOO_MANY_REQUESTS" in error_str or "40000005" in error_str:
                logger.warning(
                    "⚠️  请求频率过高。建议：\n"
                    "1. 等待几秒后再试\n"
                    "2. 检查是否有多个连接未正确关闭\n"
                    "3. 确认账户是否有请求频率限制"
                )

        # 实例化官方 SDK 的 NlsSpeechTranscriber
        # 官方 SDK 的 URL 参数应该是 None 或空字符串，SDK 会自动构建 URL
        # 或者传入完整的 WebSocket URL
        URL_attr = getattr(self.config, "get_websocket_url", None)
        if callable(URL_attr):
            url = self.config.get_websocket_url()
        else:
            endpoint = getattr(self.config, "endpoint", "cn-shanghai")
            # 确保 endpoint 不包含协议和路径
            if endpoint.startswith("http://") or endpoint.startswith("https://"):
                endpoint = endpoint.split("//")[1].split("/")[0]
            if "nls-meta" in endpoint or "aliyuncs.com" in endpoint:
                # 如果 endpoint 是完整域名，提取区域
                parts = endpoint.split(".")
                if len(parts) >= 2:
                    endpoint = parts[0].replace("nls-meta-", "").replace("nls-meta", "")
                    if not endpoint or endpoint == "aliyuncs":
                        endpoint = "cn-shanghai"
            # 构建完整的 WebSocket URL
            url = f"wss://nls-gateway.{endpoint}.aliyuncs.com/ws/v1"
            logger.debug(f"构建 WebSocket URL: endpoint={endpoint}, url={url}")

        sr = None
        start_error = {"error": None}
        connection_ready = {"ready": False, "timestamp": None}  # 添加连接就绪标志
        
        def on_start_with_error(message, *args):
            """识别启动回调，用于捕获启动错误"""
            try:
                # print(f"[ASR DEBUG] ⚡ on_start 回调被触发！")
                # print(f"[ASR DEBUG]   消息: {message}")
                # print(f"[ASR DEBUG]   args: {args}")
                logger.info(f"on_start 回调被触发，消息: {message}, args: {args}")
                if isinstance(message, str):
                    try:
                        data = json.loads(message)
                    except:
                        # 如果不是 JSON，可能是普通字符串
                        logger.info(f"on_start 收到非 JSON 消息: {message}")
                        if "error" in str(message).lower() or "fail" in str(message).lower():
                            start_error["error"] = str(message)
                        return
                else:
                    data = message
                
                # 检查是否有错误
                header = data.get("header", {})
                status = header.get("status", 0)
                status_text = header.get("status_text", "")
                
                logger.info(f"on_start 解析结果: status={status}, status_text={status_text}")
                
                if status != 20000000:  # 20000000 是成功状态码
                    error_msg = f"启动失败: status={status}, status_text={status_text}"
                    start_error["error"] = error_msg
                    logger.error(f"Aliyun NLS 启动错误: {error_msg}, 完整消息: {message}")
                else:
                    # print(f"[ASR DEBUG] ✅ on_start 回调确认启动成功: status={status}")
                    logger.info(f"Aliyun NLS 识别启动成功: {message}")
                    start_error["error"] = False  # 使用 False 表示成功（None 表示未收到回调）
                    # 设置连接就绪标志和时间戳
                    connection_ready["ready"] = True
                    connection_ready["timestamp"] = time.time()
                    # print(f"[ASR DEBUG] 已设置 start_error['error'] = False")
                    # print(f"[ASR DEBUG] 已设置 connection_ready = True (时间戳: {connection_ready['timestamp']})")
            except Exception as e:
                logger.warning(f"解析启动消息时出错: {e}, 原始消息: {message}")
                import traceback
                logger.debug(traceback.format_exc())
        
        def on_close(*args):
            """连接关闭回调"""
            logger.debug(f"Aliyun NLS 连接关闭: {args}")
        
        try:
            sr = self._nls.NlsSpeechTranscriber(
                url=url,
                appkey=self.config.app_key,
                token=token,
                on_start=on_start_with_error,
                on_result_changed=on_result_changed,  # 接收中间识别结果
                on_completed=on_completed,  # 接收最终识别结果
                on_error=on_error,
                on_close=on_close,
                callback_args=[],
            )

            # print(f"[ASR DEBUG] 准备启动 Aliyun NLS 识别:")
            # print(f"[ASR DEBUG]   - URL: {url}")
            # print(f"[ASR DEBUG]   - AppKey: {self.config.app_key}")
            # print(f"[ASR DEBUG]   - Token: {token[:30]}...")
            # print(f"[ASR DEBUG]   - Sample Rate: {getattr(self.config, 'sample_rate', 16000)}")
            # print(f"[ASR DEBUG]   - Format: pcm")
            logger.info(f"准备启动 Aliyun NLS 识别:")
            logger.info(f"  - URL: {url}")
            logger.info(f"  - AppKey: {self.config.app_key}")
            logger.info(f"  - Token: {token[:30]}...")
            logger.info(f"  - Sample Rate: {getattr(self.config, 'sample_rate', 16000)}")
            logger.info(f"  - Format: pcm")
            
            # print(f"[ASR DEBUG] 调用 sr.start()...")
            ok = sr.start(
                aformat="pcm",
                sample_rate=getattr(self.config, "sample_rate", 16000),
                ch=getattr(self.config, "channels", 1),
                enable_intermediate_result=True,  # 启用中间结果以便接收识别文本
                enable_punctuation_prediction=getattr(
                    self.config, "enable_punctuation", True
                ),
                enable_inverse_text_normalization=getattr(
                    self.config, "enable_inverse_text_normalization", True
                ),
                ex={
                    "enable_voice_detection": True,
                    "max_sentence_silence": getattr(self.config, "max_sentence_silence", 800)
                },
                timeout=10,  # 添加超时参数
            )
            
            # print(f"[ASR DEBUG] sr.start() 返回值: {ok}")
            # print(f"[ASR DEBUG] sr.start() 返回值: {ok}")
            logger.info(f"sr.start() 返回值: {ok}")
            
            # 等待一小段时间，看是否有启动回调
            # 官方 SDK 的 start() 可能返回 None，成功通过 on_start 回调通知
            wait_time = 1.0
            # print(f"[ASR DEBUG] 等待 {wait_time} 秒以接收回调...")
            # print(f"[ASR DEBUG] start_error 当前状态: {start_error}")
            logger.info(f"等待 {wait_time} 秒以接收回调...")
            time.sleep(wait_time)
            # print(f"[ASR DEBUG] 等待完成，start_error 状态: {start_error}")
            # print(f"[ASR DEBUG] result_holder 状态: {result_holder}")
            
            # 检查是否有错误回调被触发
            # start_error["error"] 的值：
            # - None: 未收到回调
            # - False: 收到成功回调（status == 20000000）
            # - str: 错误信息
            if isinstance(start_error["error"], str):
                error_msg = f"启动 Aliyun NLS 实时识别失败: {start_error['error']}"
                logger.error(error_msg)
                raise AlibabaASRException(error_msg)
            
            # 如果 start_error["error"] 是 False，说明 on_start 回调被触发且成功
            # 这意味着启动成功（即使 start() 返回 None）
            if start_error["error"] is False:
                # print(f"[ASR DEBUG] ✅ 启动成功（通过 on_start 回调确认）")
                logger.info("Aliyun NLS 启动成功（通过 on_start 回调确认）")
            # 如果 start_error["error"] 仍然是 None，说明没有收到回调，但可能回调延迟
            # 检查是否有错误，如果没有错误且 start() 不是 False，继续执行
            elif start_error["error"] is None:
                # 没有收到 on_start 回调，检查是否有错误
                if result_holder["error"]:
                    error_msg = f"启动 Aliyun NLS 实时识别失败: {result_holder['error']}"
                    logger.error(error_msg)
                    raise AlibabaASRException(error_msg)
                elif ok is False:
                    # start() 返回 False 且没有回调，可能是连接失败
                    error_msg = (
                        "启动 Aliyun NLS 实时识别失败（sr.start() 返回 False）。可能的原因：\n"
                        "1. Token 已过期或无效\n"
                        "2. AppKey 配置错误或与 Token 不匹配\n"
                        "3. 网络连接问题\n"
                        "4. 请求频率过高（TOO_MANY_REQUESTS）\n"
                        "5. SDK 版本不兼容\n\n"
                        f"💡 调试信息：\n"
                        f"   - URL: {url.split('?')[0]}...\n"
                        f"   - AppKey: {self.config.app_key[:8]}...\n"
                        f"   - Token: {token[:20]}...\n"
                        f"   - Sample Rate: {getattr(self.config, 'sample_rate', 16000)}"
                    )
                    logger.error(error_msg)
                    raise AlibabaASRException(error_msg)
                else:
                    # start() 返回 None 且没有回调，可能是回调延迟，继续执行
                    # 从调试信息看，on_start 回调已经触发，所以应该认为成功
                    # print(f"[ASR DEBUG] ⚠️  start_error 仍为 None，但 on_start 回调已触发，继续执行...")
                    logger.warning(f"start_error 仍为 None，但 on_start 回调已触发，继续执行...")

            # 在发送音频数据前，等待连接完全建立
            # 即使 on_start 回调已触发，WebSocket 连接可能还需要一点时间才能完全准备好
            if start_error["error"] is False:
                print(f"[ASR DEBUG] 等待连接完全建立...")
                
                # 等待 connection_ready 标志被设置
                max_wait_for_ready = 2.0  # 最多等待 2 秒
                wait_interval = 0.1
                waited_time = 0.0
                while not connection_ready["ready"] and waited_time < max_wait_for_ready:
                    time.sleep(wait_interval)
                    waited_time += wait_interval
                
                if connection_ready["ready"]:
                    # 连接就绪后，再等待一段时间确保 SDK 内部完全准备好
                    additional_wait = 0.5  # 额外等待 0.5 秒
                    print(f"[ASR DEBUG] 连接已就绪，额外等待 {additional_wait} 秒确保 SDK 内部完全准备好...")
                    time.sleep(additional_wait)
                else:
                    print(f"[ASR DEBUG] ⚠️  等待 {max_wait_for_ready} 秒后仍未收到连接就绪信号，继续尝试...")
                    time.sleep(0.5)  # 即使没有收到信号，也等待一下
                
                # 尝试检查 SDK 对象的状态（如果 SDK 支持）
                try:
                    # 检查 SDK 对象是否有状态属性
                    if hasattr(sr, '_status'):
                        print(f"[ASR DEBUG] SDK 状态: {sr._status}")
                    if hasattr(sr, 'status'):
                        print(f"[ASR DEBUG] SDK 状态: {sr.status}")
                    # 检查是否有 WebSocket 连接对象
                    if hasattr(sr, '_ws'):
                        ws = sr._ws
                        if hasattr(ws, 'sock'):
                            print(f"[ASR DEBUG] WebSocket 连接状态: {ws.sock is not None}")
                except Exception as e:
                    print(f"[ASR DEBUG] 无法检查 SDK 状态: {e}")
                
                print(f"[ASR DEBUG] 开始发送音频数据，总长度: {len(audio_data)} 字节")

            # 按官方示例 640 字节一片发送
            chunk_size = 640
            sent_count = 0
            max_retries = 3  # 第一块数据发送失败时重试次数
            total_chunks = (len(audio_data) + chunk_size - 1) // chunk_size
            
            for i in range(0, len(audio_data), chunk_size):
                chunk = audio_data[i : i + chunk_size]
                is_first_chunk = (sent_count == 0)
                retry_count = 0
                send_result = False
                
                # 对于第一块数据，如果发送失败，尝试重试
                # 后续数据块如果失败，直接退出（因为连接可能已断开）
                while retry_count < max_retries and not send_result:
                    if retry_count > 0:
                        # 重试前等待更长时间
                        wait_time = 0.5 * retry_count  # 递增等待时间（增加到0.5秒）
                        # print(f"[ASR DEBUG] 重试发送第 {sent_count + 1}/{total_chunks} 块数据（第 {retry_count} 次重试），等待 {wait_time:.1f} 秒...")
                        time.sleep(wait_time)
                    elif is_first_chunk:
                        # 第一块数据第一次发送前，额外等待一小段时间
                        print(f"[ASR DEBUG] 准备发送第一块数据（{len(chunk)} 字节）...")
                        time.sleep(0.2)  # 额外等待 200ms
                    
                    # 尝试发送音频数据（只在第一块、每10块或失败时打印详细日志）
                    should_log = is_first_chunk or (sent_count + 1) % 10 == 0 or retry_count > 0
                    if should_log:
                        print(f"[ASR DEBUG] 发送第 {sent_count + 1}/{total_chunks} 块音频数据...")
                    
                    try:
                        send_result = sr.send_audio(chunk)
                        # 阿里云 SDK 的 send_audio 返回 None 表示成功，False 表示失败
                        # 如果返回 None，视为成功
                        if send_result is False:
                            # 明确返回 False 才表示失败
                            send_result = False
                            if should_log:
                                # print(f"[ASR DEBUG] send_audio() 返回 False（失败）")
                                pass
                        else:
                            # None 或其他值都视为成功
                            send_result = True
                    except Exception as e:
                        # 发送时抛出异常，视为失败
                        # print(f"[ASR DEBUG] send_audio() 抛出异常: {e}")
                        logger.error(f"发送音频数据时发生异常: {e}")
                        send_result = False
                    
                    if not send_result:
                        if is_first_chunk and retry_count < max_retries - 1:
                            # 第一块数据失败，继续重试
                            retry_count += 1
                            continue
                        else:
                            # 最后一次重试也失败，或后续数据块失败
                            error_detail = (
                                f"发送音频数据失败（第 {sent_count + 1}/{total_chunks} 块）\n"
                            )
                            if is_first_chunk:
                                error_detail += f"已重试 {max_retries} 次仍失败\n"
                            error_detail += (
                                f"可能原因：\n"
                                f"1. WebSocket 连接未完全建立\n"
                                f"2. 连接已断开\n"
                                f"3. 音频数据格式不正确\n"
                                f"4. SDK 内部错误\n"
                                f"5. 网络延迟或超时"
                            )
                            logger.warning(f"发送音频数据失败: {error_detail}")
                            # print(f"[ASR DEBUG] ⚠️  {error_detail}")
                            break
                    else:
                        # 发送成功，退出重试循环
                        break
                
                if not send_result:
                    break
                    
                sent_count += 1
                # 第一块数据发送成功后，后续数据块之间的延迟可以更短
                if sent_count == 1:
                    time.sleep(0.05)  # 第一块成功后稍作等待
                else:
                    time.sleep(0.01)
            
            # print(f"[ASR DEBUG] ✅ 已成功发送 {sent_count}/{total_chunks} 块音频数据")

            # 停止识别并等待结果
            # print(f"[ASR DEBUG] 停止识别并等待结果...")
            sr.stop(timeout=10)
            
            # 等待识别结果回调（on_completed 或 on_error）
            # 最多等待 5 秒
            max_wait_time = 5.0
            wait_interval = 0.1
            waited_time = 0.0
            while waited_time < max_wait_time:
                if result_holder["text"] is not None:
                    # print(f"[ASR DEBUG] ✅ 收到识别结果: {result_holder['text']}")
                    break
                if result_holder["error"] is not None:
                    # print(f"[ASR DEBUG] ❌ 收到错误: {result_holder['error']}")
                    break
                time.sleep(wait_interval)
                waited_time += wait_interval
            
            if result_holder["text"] is None and result_holder["error"] is None:
                logger.warning(f"等待 {max_wait_time} 秒后仍未收到识别结果或错误")
                # print(f"[ASR DEBUG] ⚠️  等待 {max_wait_time} 秒后仍未收到识别结果或错误")
            
        finally:
            # 确保关闭连接，避免连接泄漏导致 TOO_MANY_REQUESTS
            if sr:
                try:
                    sr.shutdown()
                except Exception as e:
                    logger.debug(f"关闭 SDK 连接时出错（可忽略）: {e}")

        if result_holder["error"]:
            raise AlibabaASRException(result_holder["error"] or "识别失败")

        return result_holder["text"] or ""
    
    def _get_vocabulary_id(self) -> Optional[str]:
        """获取词汇表ID（用于方言优化）"""
        # 根据配置的方言返回对应的词汇表ID
        dialect_vocab_mapping = {
            "cantonese": "cantonese_vocab_v1",
            "sichuanese": "sichuanese_vocab_v1", 
            "shanghainese": "shanghainese_vocab_v1",
            "northeastern": "northeastern_vocab_v1",
            "shandong": "shandong_vocab_v1",
            "henan": "henan_vocab_v1",
            "shaanxi": "shaanxi_vocab_v1",
            "hunan": "hunan_vocab_v1",
            "jiangxi": "jiangxi_vocab_v1",
            "fujian": "fujian_vocab_v1",
            "hakka": "hakka_vocab_v1",
            "taiwanese": "taiwanese_vocab_v1"
        }
        
        current_dialect = getattr(self.config, 'current_dialect', 'auto')
        if current_dialect != 'auto' and current_dialect in dialect_vocab_mapping:
            return dialect_vocab_mapping[current_dialect]
        
        return None
    
    def _get_customization_id(self) -> Optional[str]:
        """获取定制化模型ID（用于方言优化）"""
        # 根据配置的方言返回对应的定制化模型ID
        dialect_model_mapping = {
            "cantonese": "cantonese_model_v2",
            "sichuanese": "sichuanese_model_v2",
            "shanghainese": "shanghainese_model_v2", 
            "northeastern": "northeastern_model_v2",
            "shandong": "shandong_model_v2",
            "henan": "henan_model_v2",
            "shaanxi": "shaanxi_model_v2",
            "hunan": "hunan_model_v2",
            "jiangxi": "jiangxi_model_v2",
            "fujian": "fujian_model_v2",
            "hakka": "hakka_model_v2", 
            "taiwanese": "taiwanese_model_v2"
        }
        
        current_dialect = getattr(self.config, 'current_dialect', 'auto')
        if current_dialect != 'auto' and current_dialect in dialect_model_mapping:
            return dialect_model_mapping[current_dialect]
        
        return None
    
    def set_dialect(self, dialect: str) -> bool:
        """
        设置识别方言
        
        Args:
            dialect: 方言代码 (如 'cantonese', 'sichuanese' 等)
            
        Returns:
            设置是否成功
        """
        if dialect == 'auto' or dialect in self.config.supported_dialects:
            self.config.current_dialect = dialect
            logger.info(f"设置识别方言: {dialect}")
            return True
        else:
            logger.warning(f"不支持的方言: {dialect}")
            return False
    
    def get_supported_dialects(self) -> List[str]:
        """获取支持的方言列表"""
        return self.config.supported_dialects.copy()