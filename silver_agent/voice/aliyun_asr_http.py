"""Aliyun ASR service implementation (HTTP API)."""

import base64
import hashlib
import hmac
import json
import logging
import time
from datetime import datetime
from typing import Any
from urllib.parse import urlparse

try:
    import requests
    REQUESTS_AVAILABLE = True
except ImportError:
    REQUESTS_AVAILABLE = False

logger = logging.getLogger(__name__)


class AliyunASRHTTPClient:
    """
    Aliyun ASR (Automatic Speech Recognition) client using HTTP API.

    使用阿里云智能语音交互服务进行语音识别（HTTP REST API版本）。
    """

    def __init__(self, config: Any):
        """
        Initialize Aliyun ASR client.

        Args:
            config: ASR configuration object with aliyun credentials.
        """
        self.config = config
        self.access_key_id = getattr(config, 'access_key_id', '')
        self.access_key_secret = getattr(config, 'access_key_secret', '')
        self.app_key = getattr(config, 'app_key', '')
        self.endpoint = getattr(config, 'endpoint', 'cn-shanghai') or "cn-shanghai"
        self.format = getattr(config, 'format', 'pcm')
        self.sample_rate = getattr(config, 'sample_rate', 16000)
        self.enable_punctuation = getattr(config, 'enable_punctuation', True)
        self.enable_word_time = getattr(config, 'enable_word_time', False)
        self.timeout = getattr(config, 'timeout', 30)
        
        # Token缓存
        self.token = None
        self.token_expires_in = 0
        self.token_last_updated = 0

        if not REQUESTS_AVAILABLE:
            raise ImportError(
                "requests library is required. Install it with: pip install requests"
            )

        if not self.access_key_id or not self.access_key_secret:
            raise ValueError(
                "Aliyun ASR requires access_key_id and access_key_secret"
            )
        
        # AppKey是可选的，如果没有提供，会在获取Token时使用默认值

    def recognize(self, audio_data: bytes) -> str:
        """
        Recognize speech from audio data.

        Args:
            audio_data: Raw audio data bytes (PCM, WAV, etc.).

        Returns:
            Recognized text string.

        Raises:
            Exception: If recognition fails.
        """
        # 使用阿里云智能语音交互服务进行文件转写
        # 1. 确保有有效的Token
        self._ensure_valid_token()
        
        # 2. 创建转写任务
        task_id = self._create_transcription_task(audio_data)
        
        # 3. 查询转写结果
        return self._get_transcription_result(task_id)

    def _ensure_valid_token(self) -> None:
        """
        Ensure we have a valid access token.
        Token有效期通常为1小时，需要定期刷新。
        """
        current_time = time.time()
        # 如果token不存在或即将过期（提前5分钟刷新），则获取新token
        if (not self.token or 
            current_time - self.token_last_updated > (self.token_expires_in - 300)):
            self._get_access_token()
    
    def _get_access_token(self) -> str:
        """
        Get access token from Aliyun using AccessKey.
        
        Returns:
            Access token string.
        """
        # NLS Token获取API
        # 文档: https://help.aliyun.com/document_detail/72138.html
        token_url = f"https://nls-meta.{self.endpoint}.aliyuncs.com/"
        
        # 构建获取Token的请求
        # 使用AccessKey获取Token
        timestamp = datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ")
        
        # 构建签名
        string_to_sign = f"GET\n/\n\n{timestamp}\n"
        signature = hmac.new(
            self.access_key_secret.encode("utf-8"),
            string_to_sign.encode("utf-8"),
            hashlib.sha256,
        ).hexdigest()
        
        headers = {
            "X-Acs-Date": timestamp,
            "X-Acs-Access-Key-Id": self.access_key_id,
            "X-Acs-Signature": signature,
        }
        
        try:
            response = requests.get(
                token_url,
                headers=headers,
                timeout=self.timeout,
            )
            
            if response.status_code == 200:
                result = response.json()
                self.token = result.get("Token", {}).get("Id")
                self.token_expires_in = result.get("Token", {}).get("ExpireTime", 3600)
                self.token_last_updated = time.time()
            else:
                logger.warning(f"Failed to get token: {response.status_code}, using direct AccessKey auth")
                self.token = None
                self.token_expires_in = 3600
                self.token_last_updated = time.time()
        except Exception as e:
            logger.warning(f"Error getting token: {e}, using direct AccessKey auth")
            self.token = None
            self.token_expires_in = 3600
            self.token_last_updated = time.time()
        
        return self.token

    def _create_transcription_task(self, audio_data: bytes) -> str:
        """
        Create a transcription task on Aliyun NLS.

        Args:
            audio_data: Audio data bytes.

        Returns:
            Task ID.
        """
        # 阿里云智能语音交互文件转写API
        # 文档: https://help.aliyun.com/document_detail/84428.html
        # 使用NLS的文件转写服务
        api_url = self._get_api_url("/v1/transcription")

        # 将音频编码为base64
        audio_base64 = base64.b64encode(audio_data).decode("utf-8")

        # 构建请求体（根据NLS API文档格式）
        request_body = {
            "appkey": self.app_key if self.app_key else "",  # AppKey可选
            "format": self.format.upper(),
            "sample_rate": self.sample_rate,
            "enable_punctuation_prediction": self.enable_punctuation,
            "enable_word_time_alignment": self.enable_word_time,
            "audio_data": audio_base64,
        }

        # 发送请求（使用Token或AccessKey认证）
        headers = self._build_headers("POST", api_url, request_body)
        
        try:
            response = requests.post(
                api_url,
                json=request_body,
                headers=headers,
                timeout=self.timeout,
            )

            if response.status_code != 200:
                raise Exception(
                    f"Failed to create transcription task: {response.status_code} - {response.text}"
                )

            result = response.json()
            if result.get("status") != "SUCCESS":
                raise Exception(
                    f"Failed to create task: {result.get('message', 'Unknown error')}"
                )

            task_id = result.get("task_id")
            if not task_id:
                raise Exception("No task_id returned from API")

            return task_id
        except requests.exceptions.RequestException as e:
            raise Exception(f"Network error when creating transcription task: {e}")

    def _get_transcription_result(self, task_id: str, max_wait: int = 30) -> str:
        """
        Get transcription result for a task.

        Args:
            task_id: Task ID from create_transcription_task.
            max_wait: Maximum wait time in seconds.

        Returns:
            Recognized text.
        """
        api_url = self._get_api_url(f"/v1/transcription/{task_id}")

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
                status = result.get("status", "").upper()

                if status == "SUCCESS" or status == "COMPLETED":
                    # 提取识别结果
                    transcription = result.get("transcription", "")
                    if transcription:
                        return transcription
                    
                    # 尝试其他可能的字段
                    sentences = result.get("sentences", [])
                    if sentences:
                        return " ".join([s.get("text", "") for s in sentences if s.get("text")])
                    
                    text = result.get("text", "")
                    if text:
                        return text
                    
                    raise Exception("No transcription result found in response")

                elif status == "FAILED" or status == "ERROR":
                    error_msg = result.get("message", result.get("error_message", "Unknown error"))
                    raise Exception(f"Transcription failed: {error_msg}")

                # 任务还在处理中，等待后重试
                time.sleep(1)
            except requests.exceptions.RequestException as e:
                logger.warning(f"Network error when querying transcription result: {e}, retrying...")
                time.sleep(1)

        raise Exception(f"Transcription timeout after {max_wait} seconds")

    def _get_api_url(self, path: str) -> str:
        """Get full API URL for NLS service."""
        # 根据endpoint构建完整的API URL
        if self.endpoint.startswith("http"):
            base = self.endpoint.rstrip("/")
        else:
            # NLS服务端点
            region_map = {
                "cn-shanghai": "https://nls-gateway.cn-shanghai.aliyuncs.com",
                "cn-beijing": "https://nls-gateway.cn-beijing.aliyuncs.com",
                "cn-shenzhen": "https://nls-gateway.cn-shenzhen.aliyuncs.com",
                "cn-hangzhou": "https://nls-gateway.cn-hangzhou.aliyuncs.com",
            }
            base = region_map.get(
                self.endpoint, f"https://nls-gateway.{self.endpoint}.aliyuncs.com"
            )
        
        return f"{base}{path}"

    def _build_headers(self, method: str, url: str, body: dict) -> dict:
        """
        Build request headers with Aliyun NLS authentication.
        
        NLS支持两种认证方式：
        1. Token认证（推荐）
        2. AccessKey直接认证

        Args:
            method: HTTP method.
            url: Full API URL.
            body: Request body.

        Returns:
            Headers dictionary.
        """
        headers = {
            "Content-Type": "application/json",
        }
        
        # 如果已有Token，使用Token认证
        if self.token:
            headers["X-NLS-Token"] = self.token
        else:
            # 使用AccessKey进行签名认证
            timestamp = datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ")
            
            # 构建请求体哈希
            body_str = json.dumps(body, separators=(",", ":"), ensure_ascii=False) if body else ""
            body_hash = hashlib.sha256(body_str.encode("utf-8")).hexdigest()

            # 构建签名字符串
            parsed_url = urlparse(url)
            string_to_sign = f"{method}\n{parsed_url.path}\n{parsed_url.query or ''}\n{timestamp}\n{body_hash}"
            
            # 计算签名
            signature = hmac.new(
                self.access_key_secret.encode("utf-8"),
                string_to_sign.encode("utf-8"),
                hashlib.sha256,
            ).hexdigest()

            headers.update({
                "X-Acs-Date": timestamp,
                "X-Acs-Signature": signature,
                "X-Acs-Access-Key-Id": self.access_key_id,
            })

        return headers

