"""
端到端测试环境检查脚本
在启动 main_v2.py 之前验证所有必要配置
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from dotenv import load_dotenv
load_dotenv()


def check_environment():
    """检查环境配置"""
    print("\n" + "="*60)
    print("🔧 环境配置检查")
    print("="*60)
    
    issues = []
    
    # 检查 API Key
    api_key = os.getenv("SILVER_AGENT_API_KEY") or os.getenv("OPENAI_API_KEY")
    if api_key:
        print(f"✅ API Key: {api_key[:8]}...")
    else:
        print("❌ API Key 未配置")
        issues.append("需要在 .env 中设置 SILVER_AGENT_API_KEY")
    
    # 检查 GEEK_MODE
    geek_mode = os.getenv("GEEK_MODE", "1")
    print(f"✅ GEEK_MODE: {geek_mode} ({'启用 TUI' if geek_mode == '1' else '禁用 TUI'})")
    
    # 检查 VAD 配置
    vad_sensitivity = os.getenv("VAD_SENSITIVITY", "1")
    silence_threshold = os.getenv("SILENCE_THRESHOLD", "500")
    print(f"✅ VAD 配置:")
    print(f"   - 灵敏度: {vad_sensitivity}")
    print(f"   - 静音阈值: {silence_threshold}")
    
    return len(issues) == 0, issues


def check_device():
    """检查设备连接"""
    print("\n" + "="*60)
    print("📱 设备连接检查")
    print("="*60)
    
    try:
        from phone_agent.device_factory import get_device_factory
        
        device_factory = get_device_factory()
        devices = device_factory.list_devices()
        
        if devices:
            print(f"✅ 检测到 {len(devices)} 个设备:")
            for device in devices:
                print(f"   - {device}")
            return True
        else:
            print("❌ 未检测到设备")
            print("   提示: 如果只测试语音对话，可以跳过此项")
            return False
    except Exception as e:
        print(f"❌ 设备检查失败: {e}")
        return False


def check_dependencies():
    """检查依赖库"""
    print("\n" + "="*60)
    print("📦 依赖库检查")
    print("="*60)
    
    required = [
        ("sounddevice", "音频设备"),
        ("webrtcvad", "语音检测"),
        ("numpy", "音频处理"),
        ("rtclient", "GLM-Realtime 客户端"),
        ("dotenv", "环境变量"),
    ]
    
    all_ok = True
    for module_name, desc in required:
        try:
            __import__(module_name)
            print(f"✅ {module_name}: {desc}")
        except ImportError:
            print(f"❌ {module_name}: {desc} - 未安装")
            all_ok = False
    
    return all_ok


def main():
    print("\n" + "="*60)
    print("🚀 SilverGuard 端到端测试 - 环境检查")
    print("="*60)
    
    env_ok, env_issues = check_environment()
    deps_ok = check_dependencies()
    device_ok = check_device()
    
    # 总结
    print("\n" + "="*60)
    print("📊 检查结果汇总")
    print("="*60)
    print(f"  {'✅' if env_ok else '❌'} 环境配置")
    print(f"  {'✅' if deps_ok else '❌'} 依赖库")
    print(f"  {'✅' if device_ok else '⚠️'} 设备连接 (可选)")
    
    if env_issues:
        print("\n⚠️ 需要解决的问题:")
        for issue in env_issues:
            print(f"  - {issue}")
    
    if env_ok and deps_ok:
        print("\n✅ 环境就绪，可以开始测试！")
        print("\n下一步:")
        print("  1. 确保佩戴耳机（避免回声）")
        print("  2. 运行: python main_v2.py")
        print("  3. 等待 AI 问候后开始对话")
        return True
    else:
        print("\n❌ 环境检查未通过，请先解决上述问题")
        return False


if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
