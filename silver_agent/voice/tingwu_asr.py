"""Aliyun Tingwu (通义听悟) ASR service implementation.

阿里听悟是阿里云的智能语音转文字服务，支持实时识别和文件转写。
文档: https://help.aliyun.com/product/264055.html
"""

import base64
import hashlib
import hmac
import json
import logging
import time
from datetime import datetime
from typing import Any
from urllib.parse import quote, urlparse

try:
    import requests
    REQUESTS_AVAILABLE = True
except ImportError:
    REQUESTS_AVAILABLE = False

logger = logging.getLogger(__name__)


class TingwuASRClient:
    """
    Aliyun Tingwu (通义听悟) ASR client.

    使用阿里听悟服务进行语音识别。
    支持文件转写和实时识别。
    """

    def __init__(self, config: Any):
        """
        Initialize Tingwu ASR client.

        Args:
            config: ASR configuration object with aliyun credentials.
        """
        self.config = config
        self.access_key_id = getattr(config, 'access_key_id', '')
        self.access_key_secret = getattr(config, 'access_key_secret', '')
        self.app_key = getattr(config, 'app_key', '')  # 听悟项目AppKey
        self.endpoint = getattr(config, 'endpoint', 'cn-shanghai') or "cn-shanghai"
        self.language = getattr(config, 'language', 'zh-CN')
        self.format = getattr(config, 'format', 'pcm')
        self.sample_rate = getattr(config, 'sample_rate', 16000)
        self.timeout = getattr(config, 'timeout', 30)

        if not REQUESTS_AVAILABLE:
            raise ImportError(
                "requests library is required. Install it with: pip install requests"
            )

        if not self.access_key_id or not self.access_key_secret or not self.app_key:
            raise ValueError(
                "Tingwu ASR requires access_key_id, access_key_secret, and app_key"
            )

    def recognize(self, audio_data: bytes) -> str:
        """
        Recognize speech from audio data using Tingwu file transcription.

        Args:
            audio_data: Raw audio data bytes (PCM, WAV, MP3, etc.).

        Returns:
            Recognized text string.

        Raises:
            Exception: If recognition fails.
        """
        # 使用阿里听悟文件转写API
        # 1. 创建转写任务
        task_id = self._create_transcription_task(audio_data)
        
        # 2. 查询转写结果
        return self._get_transcription_result(task_id)

    def _create_transcription_task(self, audio_data: bytes) -> str:
        """
        Create a transcription task on Tingwu.

        Args:
            audio_data: Audio data bytes.

        Returns:
            Task ID.
        """
        # 阿里听悟文件转写API
        # API文档: https://help.aliyun.com/zh/tingwu/api-tingwu-2023-09-30-createtask
        # 使用PUT方法，路径为 /openapi/tingwu/v2/tasks
        api_url = self._get_api_url("/openapi/tingwu/v2/tasks")
        
        # 添加query参数：type=offline 表示离线转写任务
        api_url_with_params = f"{api_url}?type=offline"

        # 将音频编码为base64
        audio_base64 = base64.b64encode(audio_data).decode("utf-8")

        # 构建请求体（根据官方文档格式）
        # 听悟API需要在请求中包含AppKey和Input对象
        request_body = {
            "AppKey": self.app_key,  # 听悟项目AppKey
            "Input": {
                "SourceLanguage": self._convert_language_code(self.language),
                "Format": self.format.upper(),
                "SampleRate": self.sample_rate,
                "AudioData": audio_base64,
            }
        }

        # 发送请求（使用PUT方法）
        headers = self._build_headers("PUT", api_url_with_params, request_body)
        
        try:
            response = requests.put(
                api_url_with_params,
                json=request_body,
                headers=headers,
                timeout=self.timeout,
            )

            if response.status_code != 200:
                error_text = response.text
                try:
                    error_json = response.json()
                    error_msg = error_json.get("Message", error_json.get("ErrorMessage", error_text))
                except:
                    error_msg = error_text
                raise Exception(
                    f"Failed to create transcription task: {response.status_code} - {error_msg}"
                )

            result = response.json()
            
            # 检查响应状态（根据听悟API文档，成功时返回TaskId）
            if "TaskId" not in result:
                error_msg = result.get("Message", result.get("ErrorMessage", result.get("ErrorMsg", "Unknown error")))
                raise Exception(f"Failed to create task: {error_msg}")

            task_id = result.get("TaskId")
            if not task_id:
                raise Exception("No TaskId returned from API")

            return task_id
        except requests.exceptions.RequestException as e:
            raise Exception(f"Network error when creating transcription task: {e}")

    def _get_transcription_result(self, task_id: str, max_wait: int = 60) -> str:
        """
        Get transcription result for a task.

        Args:
            task_id: Task ID from create_transcription_task.
            max_wait: Maximum wait time in seconds.

        Returns:
            Recognized text.
        """
        # 使用GetTaskInfo API查询任务结果
        # API路径: /openapi/tingwu/v2/tasks/{TaskId}
        api_url = self._get_api_url(f"/openapi/tingwu/v2/tasks/{task_id}")

        start_time = time.time()
        while time.time() - start_time < max_wait:
            try:
                headers = self._build_headers("GET", api_url, {})
                
                response = requests.get(
                    api_url,
                    headers=headers,
                    timeout=self.timeout,
                )

                if response.status_code != 200:
                    raise Exception(
                        f"Failed to get transcription result: {response.status_code} - {response.text}"
                    )

                result = response.json()
                
                # 根据听悟API文档，任务状态可能在TaskStatus字段
                status = result.get("TaskStatus", result.get("Status", "")).upper()
                
                # 检查任务是否完成
                if status == "SUCCESS" or status == "COMPLETED" or status == "FINISHED":
                    # 提取识别结果
                    # 听悟API的响应格式可能包含在Output字段中
                    output = result.get("Output", {})
                    if output:
                        # 尝试从Output中获取文本
                        transcription = output.get("Transcription", "")
                        if transcription:
                            return transcription
                        
                        # 尝试从Sentences获取
                        sentences = output.get("Sentences", [])
                        if sentences:
                            return " ".join([s.get("Text", "") for s in sentences if s.get("Text")])
                    
                    # 尝试直接从result获取
                    transcription = result.get("Transcription", "")
                    if transcription:
                        return transcription
                    
                    sentences = result.get("Sentences", [])
                    if sentences:
                        return " ".join([s.get("Text", "") for s in sentences if s.get("Text")])
                    
                    result_text = result.get("Result", "")
                    if result_text:
                        return result_text
                    
                    result_text_field = result.get("ResultText", "")
                    if result_text_field:
                        return result_text_field
                    
                    raise Exception("No transcription result found in response")

                elif status == "FAILED" or status == "ERROR":
                    error_msg = result.get("Message", result.get("ErrorMessage", result.get("ErrorMsg", "Unknown error")))
                    raise Exception(f"Transcription failed: {error_msg}")
                
                # 任务可能还在处理中（RUNNING, PENDING等状态）

                # 任务还在处理中，等待后重试
                time.sleep(2)  # 听悟API建议2秒轮询一次
            except requests.exceptions.RequestException as e:
                logger.warning(f"Network error when querying transcription result: {e}, retrying...")
                time.sleep(2)

        raise Exception(f"Transcription timeout after {max_wait} seconds")

    def _get_api_url(self, path: str) -> str:
        """Get full API URL for Tingwu service."""
        # 阿里听悟服务端点
        if self.endpoint.startswith("http"):
            base = self.endpoint.rstrip("/")
        else:
            # 根据endpoint构建完整的API URL
            # 听悟服务通常使用以下端点
            region_map = {
                "cn-shanghai": "https://tingwu.cn-shanghai.aliyuncs.com",
                "cn-beijing": "https://tingwu.cn-beijing.aliyuncs.com",
                "cn-hangzhou": "https://tingwu.cn-hangzhou.aliyuncs.com",
            }
            base = region_map.get(
                self.endpoint, f"https://tingwu.{self.endpoint}.aliyuncs.com"
            )
        
        return f"{base}{path}"

    def _build_headers(self, method: str, url: str, body: dict) -> dict:
        """
        Build request headers with Aliyun ROA signature.

        阿里听悟使用ROA签名风格进行认证。

        Args:
            method: HTTP method.
            url: Full API URL.
            body: Request body.

        Returns:
            Headers dictionary.
        """
        timestamp = datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ")
        date_stamp = timestamp.split("T")[0]
        
        # 解析URL
        parsed_url = urlparse(url)
        canonical_uri = parsed_url.path
        canonical_querystring = parsed_url.query or ""
        
        # 构建规范请求
        body_str = json.dumps(body, separators=(",", ":"), ensure_ascii=False) if body else ""
        body_hash = hashlib.sha256(body_str.encode("utf-8")).hexdigest()
        
        canonical_headers = f"host:{parsed_url.netloc}\nx-acs-date:{timestamp}\n"
        signed_headers = "host;x-acs-date"
        
        canonical_request = (
            f"{method}\n"
            f"{canonical_uri}\n"
            f"{canonical_querystring}\n"
            f"{canonical_headers}\n"
            f"{signed_headers}\n"
            f"{body_hash}"
        )
        
        # 构建待签名字符串
        algorithm = "ACS3-HMAC-SHA256"
        string_to_sign = (
            f"{algorithm}\n"
            f"{timestamp}\n"
            f"{hashlib.sha256(canonical_request.encode('utf-8')).hexdigest()}"
        )
        
        # 计算签名
        signature = hmac.new(
            self.access_key_secret.encode("utf-8"),
            string_to_sign.encode("utf-8"),
            hashlib.sha256,
        ).hexdigest()
        
        # 构建Authorization头
        authorization = (
            f"{algorithm} "
            f"Credential={self.access_key_id},"
            f"SignedHeaders={signed_headers},"
            f"Signature={signature}"
        )
        
        headers = {
            "Content-Type": "application/json",
            "X-Acs-Date": timestamp,
            "Authorization": authorization,
            "X-Acs-Version": "2023-09-30",  # 听悟API版本（根据官方文档）
        }
        
        return headers

    def _convert_language_code(self, language: str) -> str:
        """
        Convert language code to Tingwu format.
        
        Args:
            language: Language code (e.g., "zh-CN", "en-US").
            
        Returns:
            Tingwu language code (e.g., "cn", "en").
        """
        # 听悟API使用的语言代码格式
        language_map = {
            "zh-CN": "cn",
            "zh": "cn",
            "en-US": "en",
            "en": "en",
            "yue-CN": "yue",  # 粤语
        }
        return language_map.get(language, "cn")  # 默认中文

