"""
配置调整工具 - 优化低音量麦克风
根据诊断结果自动调整 .env 配置
"""

import os
import re


def update_env_file():
    """更新 .env 文件的配置"""
    env_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), '.env')
    
    if not os.path.exists(env_path):
        print("❌ .env 文件不存在")
        print("   请先从 .env.example 复制创建 .env")
        return False
    
    # 读取当前配置
    with open(env_path, 'r', encoding='utf-8') as f:
        content = f.read()
    
    # 备份
    backup_path = env_path + '.backup'
    with open(backup_path, 'w', encoding='utf-8') as f:
        f.write(content)
    print(f"✅ 已备份到: {backup_path}")
    
    # 调整配置
    changes = []
    
    # 1. 降低 SILENCE_THRESHOLD (从 500 降到 100，适应低音量)
    if re.search(r'SILENCE_THRESHOLD=\d+', content):
        content = re.sub(r'SILENCE_THRESHOLD=\d+', 'SILENCE_THRESHOLD=100', content)
        changes.append("SILENCE_THRESHOLD: 500 → 100")
    else:
        # 添加配置
        content += '\n# 音频灵敏度调整（适应低音量麦克风）\nSILENCE_THRESHOLD=100\n'
        changes.append("SILENCE_THRESHOLD: 新增 → 100")
    
    # 2. 降低 VAD_SENSITIVITY (从 1 降到 0，最宽松)
    if re.search(r'VAD_SENSITIVITY=\d+', content):
        content = re.sub(r'VAD_SENSITIVITY=\d+', 'VAD_SENSITIVITY=0', content)
        changes.append("VAD_SENSITIVITY: 1 → 0 (最宽松)")
    else:
        content += 'VAD_SENSITIVITY=0\n'
        changes.append("VAD_SENSITIVITY: 新增 → 0")
    
    # 写入新配置
    with open(env_path, 'w', encoding='utf-8') as f:
        f.write(content)
    
    print("\n✅ 配置已更新:")
    for change in changes:
        print(f"   {change}")
    
    return True


def show_system_audio_guide():
    """显示系统音频设置指南"""
    print("\n" + "="*60)
    print("🔊 Windows 系统麦克风音量调整指南")
    print("="*60)
    
    print("\n方法 1: 快速设置（推荐）")
    print("  1. 右键点击任务栏的音量图标")
    print("  2. 选择'声音设置'")
    print("  3. 向下滚动到'输入'部分")
    print("  4. 调整'输入音量'滑块（建议 80-100%）")
    print("  5. 点击'设备属性'")
    print("  6. 在'其他设备属性'中，将'级别'调到 100")
    
    print("\n方法 2: 控制面板")
    print("  1. Win + R，输入 'mmsys.cpl'，回车")
    print("  2. 切换到'录制'选项卡")
    print("  3. 双击您的麦克风")
    print("  4. 切换到'级别'选项卡")
    print("  5. 将'麦克风'和'麦克风加强'都调到最大")
    
    print("\n⚠️  注意:")
    print("  调整后请重新运行诊断脚本验证音量")


def main():
    print("\n" + "="*60)
    print("🔧 SilverGuard 配置调整工具")
    print("="*60)
    
    print("\n📊 诊断结果:")
    print("  当前音量: 50-53")
    print("  默认阈值: 500")
    print("  ❌ 音量远低于阈值，无法正常工作")
    
    print("\n💡 解决方案:")
    print("  方案 A: 提高系统麦克风音量（推荐）")
    print("  方案 B: 降低软件检测阈值（适应低音量）")
    print("  方案 C: 两者结合（最佳）")
    
    choice = input("\n请选择 (A/B/C/Enter=C): ").upper() or 'C'
    
    if choice in ['B', 'C']:
        print("\n执行方案 B: 调整软件配置...")
        if update_env_file():
            print("\n✅ 配置文件已更新")
    
    if choice in ['A', 'C']:
        show_system_audio_guide()
    
    print("\n" + "="*60)
    print("📋 后续步骤")
    print("="*60)
    print("  1. 如果调整了系统音量，请重启应用")
    print("  2. 重新运行诊断: python scripts/diagnose_audio.py")
    print("  3. 确认音量 > 300 后，开始端到端测试")
    
    print("\n💡 提示:")
    print("  配置已降低检测阈值，现在对低音量更敏感")
    print("  如果环境噪音导致误触发，可以适当提高阈值")


if __name__ == "__main__":
    main()
