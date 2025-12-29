"""
SilverGuard PhoneAgent 测试脚本
分步测试手机操控相关组件：
1. ADB 连接与设备检测
2. 截图功能
3. 基本操作 (点击、滑动、返回)
4. 应用启动
5. AutoGLM-Phone 模型连接
"""

import os
import sys
import time

# 添加项目根目录到路径
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from dotenv import load_dotenv
load_dotenv()


def test_step_1_adb_devices():
    """步骤1: 测试 ADB 连接和设备检测"""
    print("\n" + "="*60)
    print("📱 步骤 1: ADB 设备检测")
    print("="*60)
    
    try:
        from phone_agent.device_factory import get_device_factory
        
        device_factory = get_device_factory()
        print("✅ DeviceFactory 初始化成功")
        
        # 列出设备
        devices = device_factory.list_devices()
        
        if not devices:
            print("❌ 未检测到任何设备")
            print("   请检查:")
            print("   1. 手机已通过 USB 连接并开启 USB 调试")
            print("   2. 或者模拟器已启动")
            print("   3. 运行 'adb devices' 确认连接")
            return False
        
        print(f"\n📋 检测到 {len(devices)} 个设备:")
        for i, device in enumerate(devices):
            print(f"  [{i}] {device}")
        
        return True
        
    except ImportError as e:
        print(f"❌ 导入错误: {e}")
        return False
    except Exception as e:
        print(f"❌ 错误: {e}")
        import traceback
        traceback.print_exc()
        return False


def test_step_2_screenshot():
    """步骤2: 测试截图功能"""
    print("\n" + "="*60)
    print("📸 步骤 2: 截图功能测试")
    print("="*60)
    
    try:
        from phone_agent.device_factory import get_device_factory
        
        device_factory = get_device_factory()
        
        print("📷 正在获取截图...")
        start_time = time.time()
        screenshot = device_factory.get_screenshot(timeout=10)
        elapsed = time.time() - start_time
        
        if screenshot:
            print(f"✅ 截图成功!")
            print(f"   尺寸: {screenshot.width} x {screenshot.height}")
            print(f"   耗时: {elapsed:.2f}秒")
            
            # 保存截图用于验证
            save_path = os.path.join(os.path.dirname(__file__), "test_screenshot.png")
            screenshot.save(save_path)
            print(f"   已保存到: {save_path}")
            
            return True
        else:
            print("❌ 截图返回空")
            return False
        
    except Exception as e:
        print(f"❌ 截图错误: {e}")
        import traceback
        traceback.print_exc()
        return False


def test_step_3_basic_operations():
    """步骤3: 测试基本操作"""
    print("\n" + "="*60)
    print("👆 步骤 3: 基本操作测试")
    print("="*60)
    
    try:
        from phone_agent.device_factory import get_device_factory
        
        device_factory = get_device_factory()
        
        # 测试获取当前应用
        print("📱 获取当前应用...")
        try:
            current_app = device_factory.get_current_app()
            print(f"   当前应用: {current_app}")
        except Exception as e:
            print(f"   警告: 无法获取当前应用 ({e})")
        
        # 测试返回键
        print("\n🔙 测试返回键...")
        user_input = input("   按 Enter 执行返回操作，或输入 's' 跳过: ")
        if user_input.lower() != 's':
            device_factory.back()
            print("   ✅ 返回键已执行")
            time.sleep(0.5)
        
        # 测试 Home 键
        print("\n🏠 测试 Home 键...")
        user_input = input("   按 Enter 执行 Home 操作，或输入 's' 跳过: ")
        if user_input.lower() != 's':
            device_factory.home()
            print("   ✅ Home 键已执行")
            time.sleep(0.5)
        
        # 测试点击屏幕中心
        print("\n👆 测试点击操作...")
        screenshot = device_factory.get_screenshot(timeout=5)
        if screenshot:
            center_x = screenshot.width // 2
            center_y = screenshot.height // 2
            print(f"   屏幕中心: ({center_x}, {center_y})")
            user_input = input(f"   按 Enter 点击屏幕中心，或输入 's' 跳过: ")
            if user_input.lower() != 's':
                device_factory.tap(center_x, center_y)
                print("   ✅ 点击已执行")
        
        return True
        
    except Exception as e:
        print(f"❌ 操作错误: {e}")
        import traceback
        traceback.print_exc()
        return False


def test_step_4_launch_app():
    """步骤4: 测试应用启动"""
    print("\n" + "="*60)
    print("🚀 步骤 4: 应用启动测试")
    print("="*60)
    
    try:
        from phone_agent.device_factory import get_device_factory
        
        device_factory = get_device_factory()
        
        # 测试启动设置应用
        print("📱 测试启动'设置'应用...")
        user_input = input("   按 Enter 启动设置应用，或输入应用名 (如'微信')，或 's' 跳过: ")
        
        if user_input.lower() == 's':
            print("   已跳过")
            return True
        
        app_name = user_input if user_input else "设置"
        print(f"   正在启动 '{app_name}'...")
        
        success = device_factory.launch_app(app_name)
        
        if success:
            print(f"   ✅ '{app_name}' 启动成功!")
        else:
            print(f"   ⚠️ '{app_name}' 可能未找到或启动失败")
        
        time.sleep(1)
        return True
        
    except Exception as e:
        print(f"❌ 启动错误: {e}")
        import traceback
        traceback.print_exc()
        return False


def test_step_5_autoglm_model():
    """步骤5: 测试 AutoGLM-Phone 模型连接"""
    print("\n" + "="*60)
    print("🤖 步骤 5: AutoGLM-Phone 模型测试")
    print("="*60)
    
    api_key = os.getenv("SILVER_AGENT_API_KEY") or os.getenv("OPENAI_API_KEY")
    
    if not api_key:
        print("❌ 错误: 未找到 API Key")
        print("   请在 .env 文件中设置 SILVER_AGENT_API_KEY")
        return False
    
    print(f"✅ API Key 已配置: {api_key[:8]}...")
    
    try:
        from phone_agent.model import ModelClient, ModelConfig
        from phone_agent.device_factory import get_device_factory
        import base64
        from io import BytesIO
        
        # 配置模型
        model_config = ModelConfig(
            base_url=os.getenv("PHONE_API_URL", "https://open.bigmodel.cn/api/paas/v4"),
            api_key=api_key,
            model_name="autoglm-phone"
        )
        
        print("✅ ModelConfig 创建成功")
        print(f"   模型: {model_config.model_name}")
        print(f"   Base URL: {model_config.base_url}")
        
        # 创建客户端
        client = ModelClient(model_config)
        print("✅ ModelClient 创建成功")
        
        # 获取截图并测试模型
        device_factory = get_device_factory()
        screenshot = device_factory.get_screenshot(timeout=5)
        
        if screenshot:
            print("\n📤 测试模型调用...")
            print("   发送截图给 AutoGLM-Phone 模型...")
            
            # 转换截图为 base64
            buffer = BytesIO()
            screenshot.save(buffer, format="PNG")
            img_base64 = base64.b64encode(buffer.getvalue()).decode('utf-8')
            
            # 构建消息
            messages = [{
                "role": "user",
                "content": [
                    {"type": "text", "text": "描述一下当前屏幕显示的内容"},
                    {"type": "image_url", "image_url": {"url": f"data:image/png;base64,{img_base64}"}}
                ]
            }]
            
            try:
                response = client.chat(messages)
                print("✅ 模型响应成功!")
                
                # 解析响应
                if hasattr(response, 'choices') and response.choices:
                    content = response.choices[0].message.content
                    print(f"\n📝 模型回复:\n{content[:500]}...")
                else:
                    print(f"   响应: {response}")
                    
                return True
                
            except Exception as e:
                print(f"❌ 模型调用失败: {e}")
                import traceback
                traceback.print_exc()
                return False
        else:
            print("   跳过模型测试 (无截图)")
            return True
        
    except ImportError as e:
        print(f"❌ 导入错误: {e}")
        import traceback
        traceback.print_exc()
        return False
    except Exception as e:
        print(f"❌ 错误: {e}")
        import traceback
        traceback.print_exc()
        return False


def test_step_6_phone_agent():
    """步骤6: 测试完整 PhoneAgent 流程"""
    print("\n" + "="*60)
    print("🤖 步骤 6: PhoneAgent 完整流程测试")
    print("="*60)
    
    api_key = os.getenv("SILVER_AGENT_API_KEY") or os.getenv("OPENAI_API_KEY")
    
    if not api_key:
        print("❌ 错误: 未找到 API Key")
        return False
    
    try:
        from phone_agent.agent import PhoneAgent, AgentConfig
        from phone_agent.model import ModelConfig as PhoneModelConfig
        
        # 准备配置
        model_config = PhoneModelConfig(
            base_url=os.getenv("PHONE_API_URL", "https://open.bigmodel.cn/api/paas/v4"),
            api_key=api_key,
            model_name="autoglm-phone"
        )
        
        agent_config = AgentConfig(
            max_steps=5,  # 限制步数用于测试
            verbose=True
        )
        
        print("✅ PhoneAgent 配置完成")
        
        # 获取用户输入任务
        user_input = input("\n请输入测试任务 (如'打开设置')，或输入 's' 跳过: ")
        
        if user_input.lower() == 's':
            print("   已跳过")
            return True
        
        task = user_input if user_input else "打开设置"
        print(f"\n🚀 执行任务: '{task}'")
        
        # 创建 Agent
        agent = PhoneAgent(
            model_config=model_config,
            agent_config=agent_config
        )
        
        # 运行任务
        result = agent.run(task)
        
        print(f"\n✅ 任务完成!")
        print(f"   结果: {result}")
        
        return True
        
    except ImportError as e:
        print(f"❌ 导入错误: {e}")
        import traceback
        traceback.print_exc()
        return False
    except Exception as e:
        print(f"❌ PhoneAgent 错误: {e}")
        import traceback
        traceback.print_exc()
        return False


def main():
    print("\n" + "="*60)
    print("📱 SilverGuard PhoneAgent 测试")
    print("="*60)
    print("本测试将分步验证手机操控相关组件")
    print("请确保手机已通过 USB 连接并开启 USB 调试")
    print("按 Enter 继续每个步骤，或输入 'q' 退出\n")
    
    tests = [
        ("ADB 设备检测", test_step_1_adb_devices),
        ("截图功能", test_step_2_screenshot),
        ("基本操作", test_step_3_basic_operations),
        ("应用启动", test_step_4_launch_app),
        ("AutoGLM-Phone 模型", test_step_5_autoglm_model),
        ("PhoneAgent 完整流程", test_step_6_phone_agent),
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
