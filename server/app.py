#!/usr/bin/env python3
"""
Silver Agent 服务器端
处理手机APP的请求，调用AI模型，返回操作指令
"""

from fastapi import FastAPI, File, UploadFile, HTTPException
from fastapi.middleware.cors import CORSMiddleware
import base64
import json
import asyncio
import os
from typing import Dict, Any

# 简单日志配置
import logging
logging.basicConfig(level=logging.INFO)

# 导入现有的Silver Agent组件
from silver_agent.agent import SilverAgent
from silver_agent.config import SilverConfig

app = FastAPI(title="Silver Agent Server", version="1.0.0")

# 允许跨域请求
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 全局配置
config = SilverConfig()
config.load_from_env()

# 初始化组件
agent = SilverAgent(config=config)

# 初始化ASR客户端（使用ASR引擎系统）
asr_client = None
try:
    from silver_agent.voice.asr_engine import get_asr_engine
    asr_client = get_asr_engine(config.asr_config) if config.asr_config else None
    if asr_client and not asr_client.is_available():
        logging.warning("ASR引擎不可用，语音识别功能将受限")
        asr_client = None
except Exception as e:
    logging.warning(f"无法初始化ASR引擎: {e}，语音识别功能将不可用")
    asr_client = None

# 会话管理
from collections import defaultdict
import time
user_sessions = defaultdict(lambda: {
    "context": [],
    "last_activity": time.time(),
    "step_count": 0
})

@app.post("/api/voice-command")
async def process_voice_command(
    audio: UploadFile = File(...),
    screenshot: UploadFile = File(...)
):
    """
    处理语音指令
    
    Args:
        audio: 语音文件 (WAV/MP3)
        screenshot: 屏幕截图 (PNG/JPG)
    
    Returns:
        操作指令列表
    """
    try:
        # 验证文件大小和格式
        if audio.size > 10 * 1024 * 1024:  # 10MB限制
            raise HTTPException(status_code=400, detail="音频文件过大")
        
        if screenshot.size > 5 * 1024 * 1024:  # 5MB限制
            raise HTTPException(status_code=400, detail="截图文件过大")
        
        # 1. 语音识别（带重试）
        audio_data = await audio.read()
        voice_text = await retry_asr(audio_data, max_retries=3)
        
        if not voice_text or voice_text.strip() == "":
            return {
                "success": False,
                "error": "语音识别失败，请重新说话",
                "actions": []
            }
        
        # 2. 屏幕分析 + 操作规划
        screenshot_data = await screenshot.read()
        screenshot_b64 = base64.b64encode(screenshot_data).decode()
        
        # 使用Silver Agent处理（带重试）
        actions = await retry_plan_actions(voice_text, screenshot_b64, max_retries=2)
        
        return {
            "success": True,
            "recognized_text": voice_text,
            "actions": actions
        }
        
    except HTTPException:
        raise
    except Exception as e:
        import logging
        logging.error(f"处理语音指令失败: {str(e)}")
        raise HTTPException(status_code=500, detail="服务器内部错误，请稍后重试")

@app.post("/api/text-command")
async def process_text_command(
    command: dict
):
    """
    处理文字指令
    
    Args:
        command: {"text": "指令文本", "screenshot": "base64图片"}
    
    Returns:
        操作指令列表
    """
    try:
        text = command.get("text")
        screenshot_b64 = command.get("screenshot")
        
        if not text or not screenshot_b64:
            raise HTTPException(status_code=400, detail="缺少必要参数")
        
        # 规划操作
        actions = await plan_actions(text, screenshot_b64)
        
        return {
            "success": True,
            "actions": actions
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

async def plan_actions(text: str, screenshot_b64: str) -> list:
    """
    根据文本和截图规划操作
    
    Args:
        text: 用户指令文本
        screenshot_b64: 屏幕截图base64
    
    Returns:
        操作指令列表
    """
    # 使用现有的Silver Agent逻辑
    from phone_agent.model.client import MessageBuilder
    from phone_agent.actions.handler import parse_action
    import base64
    import io
    from PIL import Image
    
    try:
        # 构建消息上下文
        context = []
        
        # 添加系统提示
        context.append(MessageBuilder.create_system_message(config.system_prompt))
        
        # 添加用户指令和截图
        context.append(MessageBuilder.create_user_message(
            text=f"{text}\n\n** Screen Info **\n\n当前屏幕截图已提供",
            image_base64=screenshot_b64
        ))
        
        # 调用AI模型
        from phone_agent.model import ModelClient
        model_client = ModelClient(config.to_model_config())
        response = model_client.request(context)
        
        # 解析AI返回的操作
        action = parse_action(response.action)
        
        # 转换为APP可执行的指令格式
        actions = convert_to_app_actions(action)
        
        return actions
        
    except Exception as e:
        # 如果AI处理失败，返回简单的错误处理
        return [{
            "type": "error",
            "message": f"处理失败: {str(e)}"
        }]

def convert_to_app_actions(action: dict) -> list:
    """将Silver Agent的操作转换为APP可执行的指令"""
    actions = []
    
    if action.get("_metadata") == "do":
        action_type = action.get("action")
        
        if action_type == "Tap":
            element = action.get("element", [])
            if len(element) >= 2:
                actions.append({
                    "type": "tap",
                    "x": element[0],
                    "y": element[1],
                    "description": f"点击坐标 ({element[0]}, {element[1]})"
                })
        
        elif action_type == "Type":
            text = action.get("text", "")
            actions.append({
                "type": "input",
                "text": text,
                "description": f"输入文字: {text}"
            })
        
        elif action_type == "Swipe":
            element = action.get("element", [])
            direction = action.get("direction", "")
            if len(element) >= 2:
                # 根据方向计算终点坐标
                start_x, start_y = element[0], element[1]
                if direction == "up":
                    end_x, end_y = start_x, start_y - 300
                elif direction == "down":
                    end_x, end_y = start_x, start_y + 300
                elif direction == "left":
                    end_x, end_y = start_x - 300, start_y
                elif direction == "right":
                    end_x, end_y = start_x + 300, start_y
                else:
                    end_x, end_y = start_x, start_y
                
                actions.append({
                    "type": "swipe",
                    "startX": start_x,
                    "startY": start_y,
                    "endX": end_x,
                    "endY": end_y,
                    "description": f"向{direction}滑动"
                })
        
        elif action_type == "Launch":
            app_name = action.get("app", "")
            actions.append({
                "type": "launch",
                "app": app_name,
                "description": f"启动应用: {app_name}"
            })
        
        elif action_type == "Back":
            actions.append({
                "type": "back",
                "description": "返回上一页"
            })
        
        elif action_type == "Wait":
            duration = action.get("duration", 2000)
            actions.append({
                "type": "wait",
                "duration": duration,
                "description": f"等待 {duration}ms"
            })
    
    elif action.get("_metadata") == "finish":
        actions.append({
            "type": "finish",
            "message": action.get("message", "任务完成"),
            "description": "任务完成"
        })
    
    return actions

@app.get("/api/health")
async def health_check():
    """健康检查"""
    return {"status": "ok", "message": "Silver Agent Server is running"}

@app.get("/api/supported-apps")
async def get_supported_apps():
    """获取支持的应用列表"""
    # 返回支持的应用列表
    apps = [
        {"name": "微信", "package": "com.tencent.mm"},
        {"name": "淘宝", "package": "com.taobao.taobao"},
        {"name": "抖音", "package": "com.ss.android.ugc.aweme"},
        # ... 更多应用
    ]
    return {"apps": apps}

async def retry_asr(audio_data: bytes, max_retries: int = 3) -> str:
    """带重试的语音识别"""
    if not asr_client:
        raise HTTPException(status_code=503, detail="ASR服务不可用，请配置ASR引擎")
    
    for attempt in range(max_retries):
        try:
            # 使用ASR引擎的transcribe方法
            if hasattr(asr_client, 'transcribe'):
                result = asr_client.transcribe(audio_data)
                if result and result.strip():
                    return result
            elif hasattr(asr_client, 'recognize_stream'):
                # 如果是异步方法
                result = await asr_client.recognize_stream(audio_data)
                if result and result.strip():
                    return result
            else:
                raise ValueError("ASR客户端不支持识别方法")
        except Exception as e:
            if attempt == max_retries - 1:
                logging.error(f"ASR识别失败: {e}")
                raise HTTPException(status_code=500, detail=f"语音识别失败: {str(e)}")
            await asyncio.sleep(1)  # 重试前等待1秒
    return ""

async def retry_plan_actions(text: str, screenshot_b64: str, max_retries: int = 2) -> list:
    """带重试的操作规划"""
    for attempt in range(max_retries):
        try:
            actions = await plan_actions(text, screenshot_b64)
            if actions and len(actions) > 0:
                return actions
        except Exception as e:
            if attempt == max_retries - 1:
                # 最后一次失败，返回友好的错误信息
                return [{
                    "type": "error",
                    "message": "抱歉，我暂时无法理解您的指令，请重新尝试"
                }]
            await asyncio.sleep(0.5)
    return []

@app.post("/api/session/{session_id}/command")
async def process_session_command(
    session_id: str,
    command: dict
):
    """
    处理带会话上下文的指令
    
    Args:
        session_id: 会话ID
        command: {"text": "指令文本", "screenshot": "base64图片"}
    """
    try:
        # 获取或创建会话
        session = user_sessions[session_id]
        session["last_activity"] = time.time()
        
        text = command.get("text")
        screenshot_b64 = command.get("screenshot")
        
        if not text or not screenshot_b64:
            raise HTTPException(status_code=400, detail="缺少必要参数")
        
        # 使用会话上下文规划操作
        actions = await plan_actions_with_context(session, text, screenshot_b64)
        
        # 更新会话状态
        session["step_count"] += 1
        
        return {
            "success": True,
            "session_id": session_id,
            "step_count": session["step_count"],
            "actions": actions
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

async def plan_actions_with_context(session: dict, text: str, screenshot_b64: str) -> list:
    """使用会话上下文规划操作"""
    # 这里可以利用历史对话上下文来提供更好的操作规划
    # 暂时使用基础版本
    return await plan_actions(text, screenshot_b64)

@app.delete("/api/session/{session_id}")
async def clear_session(session_id: str):
    """清除会话"""
    if session_id in user_sessions:
        del user_sessions[session_id]
    return {"success": True, "message": "会话已清除"}

# 定期清理过期会话
@app.on_event("startup")
async def startup_event():
    """启动时的初始化"""
    import asyncio
    asyncio.create_task(cleanup_expired_sessions())

async def cleanup_expired_sessions():
    """清理过期会话"""
    while True:
        current_time = time.time()
        expired_sessions = [
            session_id for session_id, session in user_sessions.items()
            if current_time - session["last_activity"] > 3600  # 1小时过期
        ]
        
        for session_id in expired_sessions:
            del user_sessions[session_id]
        
        await asyncio.sleep(300)  # 每5分钟清理一次

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8080)