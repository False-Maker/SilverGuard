"""
SilverGuard 语音模型测试脚本
分步测试语音相关组件：
1. 音频设备检测
2. 录音功能 (VoiceRecorder)
3. 播放功能 (AudioPlayer)
4. GLM-Realtime 连接
"""

import os
import sys
import time

# 添加项目根目录到路径
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from dotenv import load_dotenv
load_dotenv()

def test_step_1_audio_devices():
    """步骤1: 测试音频设备检测"""
    print("\n" + "="*60)
    print("📎 步骤 1: 音频设备检测")
    print("="*60)
    
    try:
        import sounddevice as sd
        print("✅ sounddevice 库已安装")
        
        # 列出所有音频设备
        devices = sd.query_devices()
        print(f"\n📋 检测到 {len(devices)} 个音频设备:")
        
        for i, d in enumerate(devices):
            device_type = ""
            if d['max_input_channels'] > 0:
                device_type += "🎤 输入"
            if d['max_output_channels'] > 0:
                device_type += "🔊 输出"
            print(f"  [{i}] {d['name']} ({device_type})")
        
        # 检查默认设备
        default_input = sd.query_devices(kind='input')
        default_output = sd.query_devices(kind='output')
        print(f"\n🎤 默认输入设备: {default_input['name']}")
        print(f"🔊 默认输出设备: {default_output['name']}")
        
        return True
        
    except ImportError:
        print("❌ 错误: sounddevice 未安装。请运行: pip install sounddevice")
        return False
    except Exception as e:
        print(f"❌ 错误: {e}")
        return False


def test_step_2_voice_recorder():
    """步骤2: 测试录音功能"""
    print("\n" + "="*60)
    print("🎤 步骤 2: 录音功能测试")
    print("="*60)
    
    try:
        from silver_agent.config.config import SilverConfig as Config
        from silver_agent.voice.recorder import VoiceRecorder
        
        config = Config()
        recorder = VoiceRecorder(config)
        print("✅ VoiceRecorder 初始化成功")
        
        print("\n📢 开始录音测试 (3秒)...")
        print("   请对着麦克风说话...")
        
        recorder.start()
        time.sleep(3)
        recorder.stop()
        
        print("✅ 录音测试完成")
        return True
        
    except ImportError as e:
        print(f"❌ 导入错误: {e}")
        return False
    except Exception as e:
        print(f"❌ 录音错误: {e}")
        return False


def test_step_3_audio_player():
    """步骤3: 测试播放功能"""
    print("\n" + "="*60)
    print("🔊 步骤 3: 音频播放测试")
    print("="*60)
    
    try:
        from silver_agent.voice.audio_player import AudioPlayer
        import numpy as np
        
        player = AudioPlayer(sample_rate=24000)
        print("✅ AudioPlayer 初始化成功")
        
        # 生成测试音频 (1秒 440Hz 正弦波)
        duration = 1.0
        frequency = 440
        sample_rate = 24000
        t = np.linspace(0, duration, int(sample_rate * duration), False)
        audio = (np.sin(2 * np.pi * frequency * t) * 8000).astype(np.int16)
        
        print("\n📢 播放测试音频 (440Hz 蜂鸣声)...")
        player.start()
        player.play_chunk(audio.tobytes())
        time.sleep(1.5)  # 等待播放完成
        player.stop()
        
        print("✅ 播放测试完成")
        return True
        
    except ImportError as e:
        print(f"❌ 导入错误: {e}")
        return False
    except Exception as e:
        print(f"❌ 播放错误: {e}")
        return False


def test_step_4_glm_connection():
    """步骤4: 测试 GLM-Realtime 连接"""
    print("\n" + "="*60)
    print("🌐 步骤 4: GLM-Realtime 连接测试")
    print("="*60)
    
    api_key = os.getenv("SILVER_AGENT_API_KEY") or os.getenv("OPENAI_API_KEY")
    
    if not api_key:
        print("❌ 错误: 未找到 API Key")
        print("   请在 .env 文件中设置 SILVER_AGENT_API_KEY")
        return False
    
    print(f"✅ API Key 已配置: {api_key[:8]}...")
    
    try:
        import asyncio
        from rtclient import RTLowLevelClient
        
        print("✅ rtclient 库已安装")
        
        async def test_connection():
            print("\n🔗 正在连接 GLM-Realtime API...")
            try:
                async with RTLowLevelClient(
                    url="wss://open.bigmodel.cn/api/paas/v4/realtime",
                    headers={"Authorization": f"Bearer {api_key}"}
                ) as client:
                    print("✅ WebSocket 连接成功!")
                    
                    # 等待 session.created 事件
                    async for msg in client:
                        msg_type = getattr(msg, 'type', type(msg).__name__)
                        if msg_type == "session.created":
                            print("✅ 会话已创建!")
                            return True
                        elif msg_type == "error":
                            print(f"❌ 错误: {msg}")
                            return False
                        # 超时保护
                        break
                    
                    return True
                    
            except Exception as e:
                print(f"❌ 连接失败: {e}")
                return False
        
        result = asyncio.run(test_connection())
        return result
        
    except ImportError as e:
        print(f"❌ 导入错误: {e}")
        print("   请确保已安装 rtclient: pip install rtclient")
        return False


def main():
    print("\n" + "="*60)
    print("🎵 SilverGuard 语音模型测试")
    print("="*60)
    print("本测试将分步验证语音相关组件")
    print("按 Enter 继续每个步骤，或输入 'q' 退出\n")
    
    tests = [
        ("音频设备检测", test_step_1_audio_devices),
        ("录音功能", test_step_2_voice_recorder),
        ("播放功能", test_step_3_audio_player),
        ("GLM-Realtime 连接", test_step_4_glm_connection),
    ]
    
    results = {}
    
    for name, test_func in tests:
        user_input = input(f"\n▶ 按 Enter 测试 '{name}'，或输入 'q' 退出: ")
        if user_input.lower() == 'q':
            print("测试已取消")
            break
        
        try:
            success = test_func()
            results[name] = "✅ 通过" if success else "❌ 失败"
        except Exception as e:
            print(f"❌ 测试异常: {e}")
            results[name] = "❌ 异常"
    
    # 打印测试结果汇总
    print("\n" + "="*60)
    print("📊 测试结果汇总")
    print("="*60)
    for name, result in results.items():
        print(f"  {result} {name}")
    
    print("\n测试完成！")


if __name__ == "__main__":
    main()
