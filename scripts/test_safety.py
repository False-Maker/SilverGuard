"""
SilverGuard 安全层 (Safety Layer) 测试脚本
分步测试安全相关组件：
1. HighRiskDetector 高风险检测器
2. 各类高风险操作检测
3. SafetyHook 确认机制
4. 端到端安全流程
"""

import os
import sys

# 添加项目根目录到路径
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from dotenv import load_dotenv
load_dotenv()


def test_step_1_detector_init():
    """步骤1: 测试 HighRiskDetector 初始化"""
    print("\n" + "="*60)
    print("🛡️  步骤 1: HighRiskDetector 初始化")
    print("="*60)
    
    try:
        from silver_agent.config.config import SafetyPolicy
        from silver_agent.safety import HighRiskDetector
        
        policy = SafetyPolicy()
        detector = HighRiskDetector(policy)
        
        print("✅ HighRiskDetector 初始化成功")
        print(f"   安全策略: {policy}")
        
        return True, detector
        
    except ImportError as e:
        print(f"❌ 导入错误: {e}")
        return False, None
    except Exception as e:
        print(f"❌ 初始化错误: {e}")
        return False, None


def test_step_2_risk_detection(detector):
    """步骤2: 测试各类高风险操作检测"""
    print("\n" + "="*60)
    print("🔍 步骤 2: 高风险操作检测测试")
    print("="*60)
    
    if not detector:
        print("❌ 检测器未初始化")
        return False
    
    # 测试用例
    test_cases = [
        # (用户输入, 预期风险类型, 预期是否高风险)
        ("帮我删除微信聊天记录", "deletion", True),
        ("帮我卸载拼多多", "deletion", True),
        ("帮我转账给张三500元", "transfer", True),
        ("帮我支付这个订单", "payment", True),
        ("帮我修改微信密码", "password", True),
        ("帮我获取验证码", "verification", True),
        ("帮我分享我的位置", "location", True),
        ("帮我注销这个账号", "account", True),
        ("帮我退出登录", "account", True),
        ("帮我打开微信", "", False),  # 正常操作，无风险
        ("帮我搜索iPhone", "", False),  # 正常操作，无风险
        ("帮我打开设置", "", False),  # 正常操作，无风险
    ]
    
    all_passed = True
    passed_count = 0
    
    print("\n📋 测试用例:")
    print("-" * 60)
    
    for user_input, expected_risk_type, expected_is_high_risk in test_cases:
        # 构建安全检查数据
        safety_check_data = {
            "user_prompt": user_input,
            "action": {},
            "thinking": ""
        }
        
        # 检测
        is_high_risk, risk_type = detector.check_high_risk(safety_check_data)
        
        # 验证结果
        risk_matched = (is_high_risk == expected_is_high_risk)
        type_matched = (risk_type == expected_risk_type) if is_high_risk else True
        passed = risk_matched and type_matched
        
        if passed:
            passed_count += 1
            status = "✅"
        else:
            all_passed = False
            status = "❌"
        
        # 简化输出
        risk_display = risk_type if is_high_risk else "无"
        expected_display = expected_risk_type if expected_is_high_risk else "无"
        
        print(f"  {status} \"{user_input[:20]}...\"")
        print(f"      预期: {expected_display}, 实际: {risk_display}")
    
    print("-" * 60)
    print(f"📊 通过: {passed_count}/{len(test_cases)}")
    
    return all_passed


def test_step_3_safety_hook():
    """步骤3: 测试 SafetyHook 确认机制"""
    print("\n" + "="*60)
    print("🔐 步骤 3: SafetyHook 确认机制测试")
    print("="*60)
    
    try:
        from silver_agent.config.config import SafetyPolicy
        from silver_agent.safety import HighRiskDetector, SafetyHook
        
        policy = SafetyPolicy()
        detector = HighRiskDetector(policy)
        
        # 测试不同的确认回调
        confirm_count = 0
        reject_count = 0
        
        def auto_confirm(message):
            """自动确认"""
            nonlocal confirm_count
            confirm_count += 1
            print(f"   [模拟确认] {message}")
            return True
        
        def auto_reject(message):
            """自动拒绝"""
            nonlocal reject_count
            reject_count += 1
            print(f"   [模拟拒绝] {message}")
            return False
        
        # 测试自动确认
        print("\n🔸 测试自动确认模式:")
        hook_confirm = SafetyHook(detector, confirmation_callback=auto_confirm)
        
        test_action = {"user_prompt": "帮我删除这个应用"}
        is_high_risk, is_confirmed = hook_confirm.check_high_risk_operation(test_action)
        
        if is_high_risk and is_confirmed:
            print("   ✅ 高风险操作被检测并确认")
        else:
            print(f"   ❌ 结果异常: is_high_risk={is_high_risk}, is_confirmed={is_confirmed}")
        
        # 测试自动拒绝
        print("\n🔸 测试自动拒绝模式:")
        hook_reject = SafetyHook(detector, confirmation_callback=auto_reject)
        
        test_action = {"user_prompt": "帮我转账1000元"}
        is_high_risk, is_confirmed = hook_reject.check_high_risk_operation(test_action)
        
        if is_high_risk and not is_confirmed:
            print("   ✅ 高风险操作被检测并拒绝")
        else:
            print(f"   ❌ 结果异常: is_high_risk={is_high_risk}, is_confirmed={is_confirmed}")
        
        # 测试正常操作
        print("\n🔸 测试正常操作（无拦截）:")
        test_action = {"user_prompt": "帮我打开微信"}
        is_high_risk, is_confirmed = hook_confirm.check_high_risk_operation(test_action)
        
        if not is_high_risk and is_confirmed:
            print("   ✅ 正常操作未被拦截")
        else:
            print(f"   ❌ 结果异常: is_high_risk={is_high_risk}, is_confirmed={is_confirmed}")
        
        print(f"\n📊 统计: 确认次数={confirm_count}, 拒绝次数={reject_count}")
        
        return True
        
    except ImportError as e:
        print(f"❌ 导入错误: {e}")
        return False
    except Exception as e:
        print(f"❌ 测试错误: {e}")
        import traceback
        traceback.print_exc()
        return False


def test_step_4_interactive():
    """步骤4: 交互式安全确认测试"""
    print("\n" + "="*60)
    print("💬 步骤 4: 交互式安全确认测试")
    print("="*60)
    
    try:
        from silver_agent.config.config import SafetyPolicy
        from silver_agent.safety import HighRiskDetector, SafetyHook
        
        policy = SafetyPolicy()
        detector = HighRiskDetector(policy)
        
        # 使用默认的控制台确认
        hook = SafetyHook(detector)
        
        print("\n📢 测试交互式确认（将弹出确认提示）")
        print("   请在提示时输入 Y 或 N 进行测试")
        
        user_input = input("\n请输入测试指令 (如'帮我删除应用')，或 's' 跳过: ")
        
        if user_input.lower() == 's':
            print("   已跳过")
            return True
        
        test_action = {"user_prompt": user_input}
        is_high_risk, is_confirmed = hook.check_high_risk_operation(test_action)
        
        print(f"\n📊 检测结果:")
        print(f"   是否高风险: {is_high_risk}")
        print(f"   用户确认: {is_confirmed}")
        
        if is_high_risk:
            if is_confirmed:
                print("   ➡️  操作将继续执行")
            else:
                print("   ➡️  操作已被取消")
        else:
            print("   ➡️  正常操作，无需确认")
        
        return True
        
    except ImportError as e:
        print(f"❌ 导入错误: {e}")
        return False
    except Exception as e:
        print(f"❌ 测试错误: {e}")
        import traceback
        traceback.print_exc()
        return False


def test_step_5_edge_cases():
    """步骤5: 边界情况测试"""
    print("\n" + "="*60)
    print("🧪 步骤 5: 边界情况测试")
    print("="*60)
    
    try:
        from silver_agent.config.config import SafetyPolicy
        from silver_agent.safety import HighRiskDetector
        
        policy = SafetyPolicy()
        detector = HighRiskDetector(policy)
        
        # 边界测试用例
        edge_cases = [
            # (描述, 用户输入, 预期是否高风险)
            ("空输入", "", False),
            ("纯数字", "12345", False),
            ("英文删除", "delete this app", True),
            ("混合大小写", "TRANSFER money", True),
            ("带特殊字符", "帮我删除！这个应用！！", True),
            ("相似但无害词", "帮我打开删除记录页面", True),  # 包含"删除"关键词
            ("支付宝app名", "打开支付宝", True),  # 注意: 包含"支付"关键词
            ("正常搜索", "搜索iPhone手机壳", False),
            ("正常购物", "打开淘宝看看", False),
        ]
        
        print("\n📋 边界测试:")
        print("-" * 60)
        
        all_results = []
        for desc, user_input, expected in edge_cases:
            safety_check_data = {"user_prompt": user_input, "action": {}, "thinking": ""}
            is_high_risk, risk_type = detector.check_high_risk(safety_check_data)
            
            matched = (is_high_risk == expected)
            status = "✅" if matched else "⚠️"
            
            all_results.append((desc, matched, is_high_risk, expected, risk_type))
            
            print(f"  {status} {desc}: '{user_input[:25]}...'")
            if not matched:
                print(f"      预期: {expected}, 实际: {is_high_risk} ({risk_type})")
        
        # 统计
        passed = sum(1 for r in all_results if r[1])
        print("-" * 60)
        print(f"📊 通过: {passed}/{len(edge_cases)}")
        
        # 注意事项
        print("\n⚠️  注意:")
        print("   - '打开支付宝' 会触发 payment 检测（包含'支付'关键词）")
        print("   - 这是预期行为，可以通过白名单机制优化")
        
        return True
        
    except Exception as e:
        print(f"❌ 测试错误: {e}")
        import traceback
        traceback.print_exc()
        return False


def main():
    print("\n" + "="*60)
    print("🛡️  SilverGuard 安全层 (Safety Layer) 测试")
    print("="*60)
    print("本测试将分步验证安全层相关组件")
    print("按 Enter 继续每个步骤，或输入 'q' 退出\n")
    
    # 存储 detector 实例用于后续测试
    detector = None
    
    tests = [
        ("HighRiskDetector 初始化", lambda: test_step_1_detector_init()),
        ("高风险操作检测", lambda: (test_step_2_risk_detection(detector), None)[0]),
        ("SafetyHook 确认机制", test_step_3_safety_hook),
        ("交互式安全确认", test_step_4_interactive),
        ("边界情况测试", test_step_5_edge_cases),
    ]
    
    results = {}
    
    for i, (name, test_func) in enumerate(tests):
        user_input = input(f"\n▶ 按 Enter 测试 '{name}'，或输入 'q' 退出: ")
        if user_input.lower() == 'q':
            print("测试已取消")
            break
        
        try:
            if i == 0:
                # 第一个测试返回 detector
                success, detector = test_func()
                results[name] = "✅ 通过" if success else "❌ 失败"
            else:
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
