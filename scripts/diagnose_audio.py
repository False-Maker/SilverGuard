"""
语音转录问题诊断脚本
帮助排查语音识别失败的原因
"""

import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from dotenv import load_dotenv
load_dotenv()


def check_audio_input():
    """检查音频输入质量"""
    print("\n" + "="*60)
    print("🎤 音频输入质量测试")
    print("="*60)
    
    try:
        from silver_agent.config.config import SilverConfig as Config
        from silver_agent.voice.recorder import VoiceRecorder
        import numpy as np
        
        config = Config()
        recorder = VoiceRecorder(config)
        
        print("\n📢 开始录音测试 (5秒)")
        print("   请对着麦克风清晰地说: '你好，测试语音识别'")
        print("   3...")
        time.sleep(1)
        print("   2...")
        time.sleep(1)
        print("   1...")
        time.sleep(1)
        print("   现在开始说话！")
        
        recorder.start()
        
        # 收集5秒音频
        audio_chunks = []
        start_time = time.time()
        
        for packet in recorder.listen_packet():
            if packet:
                audio_chunks.append(packet)
                
                # 分析音量
                audio_array = np.frombuffer(packet, dtype=np.int16)
                volume = np.abs(audio_array).mean()
                
                print(f"   音量: {volume:.0f} {'✅ 良好' if volume > 500 else '⚠️ 过低'}")
                
                if time.time() - start_time > 5:
                    break
        
        recorder.stop()
        
        if audio_chunks:
            total_audio = b''.join(audio_chunks)
            print(f"\n✅ 录音完成")
            print(f"   总长度: {len(total_audio)} 字节")
            print(f"   音频块数: {len(audio_chunks)}")
            
            # 建议
            avg_volume = np.frombuffer(total_audio, dtype=np.int16).mean()
            if avg_volume < 300:
                print("\n⚠️ 建议: 音量过低，请:")
                print("   1. 靠近麦克风说话")
                print("   2. 提高系统麦克风音量")
                print("   3. 检查麦克风是否静音")
            
            return True
        else:
            print("❌ 未检测到音频")
            return False
        
    except Exception as e:
        print(f"❌ 测试失败: {e}")
        import traceback
        traceback.print_exc()
        return False


def diagnose_vad():
    """诊断 VAD 配置"""
    print("\n" + "="*60)
    print("🔍 VAD 配置诊断")
    print("="*60)
    
    vad_sensitivity = os.getenv("VAD_SENSITIVITY", "1")
    silence_threshold = os.getenv("SILENCE_THRESHOLD", "500")
    
    print(f"\n当前配置:")
    print(f"  VAD_SENSITIVITY: {vad_sensitivity}")
    print(f"  SILENCE_THRESHOLD: {silence_threshold}")
    
    print(f"\n💡 建议:")
    if int(silence_threshold) < 300:
        print("  ⚠️ SILENCE_THRESHOLD 过低，可能导致噪音被误识别为语音")
        print("     建议设置为 500-800")
    elif int(silence_threshold) > 1000:
        print("  ⚠️ SILENCE_THRESHOLD 过高，可能导致正常语音被忽略")
        print("     建议设置为 500-800")
    else:
        print("  ✅ 配置合理")
    
    return True


def test_glm_transcription():
    """测试 GLM-Realtime 转录功能"""
    print("\n" + "="*60)
    print("🌐 GLM-Realtime 转录测试")
    print("="*60)
    
    print("\n💡 常见转录失败原因:")
    print("  1. 音频过短（< 0.5秒）")
    print("  2. 音频质量差（噪音过大）")
    print("  3. 音量过低")
    print("  4. 网络延迟")
    print("  5. 模型不支持的语言/方言")
    
    print("\n🔧 解决方案:")
    print("  1. 说话清晰、语速适中")
    print("  2. 确保环境安静")
    print("  3. 使用质量较好的麦克风")
    print("  4. 检查网络连接")
    
    return True


def main():
    print("\n" + "="*60)
    print("🔍 SilverGuard 语音转录问题诊断")
    print("="*60)
    
    print("\n📋 诊断步骤:")
    print("  1. 音频输入质量测试")
    print("  2. VAD 配置检查")
    print("  3. 转录问题分析")
    
    input("\n按 Enter 开始诊断...")
    
    # 1. 音频输入测试
    audio_ok = check_audio_input()
    
    # 2. VAD 配置
    vad_ok = diagnose_vad()
    
    # 3. 转录建议
    test_glm_transcription()
    
    # 总结
    print("\n" + "="*60)
    print("📊 诊断总结")
    print("="*60)
    
    if audio_ok:
        print("✅ 音频输入正常")
        print("\n💡 如果仍然遇到转录失败，建议:")
        print("  1. 说话时停顿更长时间（让 VAD 检测到语音结束）")
        print("  2. 说话更清晰、语速更慢")
        print("  3. 检查是否使用了方言（改用普通话）")
        print("  4. 增加 SILENCE_THRESHOLD 到 800")
    else:
        print("❌ 音频输入有问题，请先解决音频输入问题")


if __name__ == "__main__":
    main()
