#!/usr/bin/env python3
"""
Silver Agent CLI - Senior-friendly AI-powered phone automation.

Usage:
    python silver_main.py [OPTIONS]

Environment Variables:
    SILVER_AGENT_BASE_URL: Model API base URL (default: http://localhost:8000/v1)
    SILVER_AGENT_MODEL: Model name (default: autoglm-phone-9b)
    SILVER_AGENT_API_KEY: API key for model authentication (default: EMPTY)
    SILVER_AGENT_MAX_STEPS: Maximum steps per task (default: 100)
    SILVER_AGENT_DEVICE_ID: ADB device ID for multi-device setups
"""

# Suppress third-party warnings before importing other modules
from suppress_warnings import setup_clean_environment
setup_clean_environment()

import argparse
import os
import sys

# Load .env file if exists (for environment variables like ALIYUN_ACCESS_KEY_ID)
try:
    from dotenv import load_dotenv
    from pathlib import Path
    env_path = Path(__file__).parent / '.env'
    if env_path.exists():
        load_dotenv(env_path)
        # 检查多种可能的命名方式
        has_config = (
            os.getenv("ALIYUN_ACCESS_KEY_ID") or
            os.getenv("ALIBABA_ACCESS_KEY_ID") or
            os.getenv("SILVER_ASR_ACCESS_KEY_ID")
        )
        if has_config:
            print(f"[DEBUG] ✅ 已从 .env 文件加载阿里云配置")
        else:
            print(f"[DEBUG] ⚠️  .env 文件存在但未找到 AccessKey ID（检查了 ALIYUN_*, ALIBABA_*, SILVER_ASR_*）")
    else:
        print(f"[DEBUG] ⚠️  .env 文件不存在: {env_path}")
except ImportError:
    # python-dotenv not installed, skip .env loading
    print("[DEBUG] ⚠️  python-dotenv 未安装，无法加载 .env 文件。请运行: pip install python-dotenv")
except Exception as e:
    print(f"[DEBUG] ⚠️  加载 .env 文件时出错: {e}")

from silver_agent.agent import SilverAgent
from silver_agent.config.config import SilverConfig
from silver_agent.config.silver_prompts_zh import SYSTEM_PROMPT as SILVER_SYSTEM_PROMPT


def parse_args() -> argparse.Namespace:
    """Parse command line arguments."""
    parser = argparse.ArgumentParser(
        description="Silver Agent - Senior-friendly AI-powered phone automation",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
    # Run with default settings
    python silver_main.py

    # Specify model endpoint
    python silver_main.py --base-url http://localhost:8000/v1

    # Use voice input
    python silver_main.py --voice

    # Run with specific device
    python silver_main.py --device-id emulator-5554
        """,
    )

    # Model options
    parser.add_argument(
        "--base-url",
        type=str,
        default=os.getenv("SILVER_AGENT_BASE_URL", "https://open.bigmodel.cn/api/paas/v4"),
        help="Model API base URL",
    )

    parser.add_argument(
        "--model",
        type=str,
        default=os.getenv("SILVER_AGENT_MODEL", "autoglm-phone"),
        help="Model name",
    )

    parser.add_argument(
        "--apikey",
        type=str,
        default=os.getenv("SILVER_AGENT_API_KEY", "c5fb111a32354f50bacde7f5f5fa1cad.tGtZcvMLcMHl1g2G"),
        help="API key for model authentication",
    )

    parser.add_argument(
        "--max-steps",
        type=int,
        default=int(os.getenv("SILVER_AGENT_MAX_STEPS", "100")),
        help="Maximum steps per task",
    )

    # Device options
    parser.add_argument(
        "--device-id",
        "-d",
        type=str,
        default=os.getenv("SILVER_AGENT_DEVICE_ID"),
        help="ADB device ID",
    )

    # Silver Agent specific options
    parser.add_argument(
        "--voice",
        action="store_true",
        help="Enable voice input mode",
    )

    parser.add_argument(
        "--quiet", "-q", action="store_true", help="Suppress verbose output"
    )

    parser.add_argument(
        "--lang",
        type=str,
        choices=["cn", "en"],
        default=os.getenv("SILVER_AGENT_LANG", "cn"),
        help="Language for system prompt (cn or en, default: cn)",
    )
    
    # Geek Mode: VAD tuning options
    parser.add_argument(
        "--vad-level",
        type=int,
        choices=[0, 1, 2, 3],
        default=int(os.getenv("VAD_SENSITIVITY", "1")),
        help="VAD sensitivity level (0=least aggressive, 3=most aggressive, default: 1)",
    )
    
    parser.add_argument(
        "--silence-threshold",
        type=int,
        default=int(os.getenv("SILENCE_THRESHOLD", "500")),
        help="Volume threshold for speech detection (default: 500)",
    )

    parser.add_argument(
        "task",
        nargs="?",
        type=str,
        help="Task to execute (interactive mode if not provided)",
    )

    return parser.parse_args()


def main():
    """Main entry point."""
    args = parse_args()

    # Create Silver Agent configuration
    config = SilverConfig(
        max_steps=args.max_steps,
        device_id=args.device_id,
        verbose=not args.quiet,
        lang=args.lang,
        base_url=args.base_url,
        model_name=args.model,
        api_key=args.apikey,
        enable_voice_input=args.voice,
        # Geek Mode: VAD tuning
        vad_sensitivity=args.vad_level,
        silence_threshold=args.silence_threshold,
    )
    
    # Debug: 检查 ASR 配置是否已加载
    if args.voice and config.verbose:
        asr = config.asr_config
        if asr.access_key_id:
            print(f"[DEBUG] ✅ ASR 配置已加载:")
            print(f"[DEBUG]   - access_key_id={asr.access_key_id[:8]}...")
            print(f"[DEBUG]   - app_key={'已配置' if asr.app_key else '❌ 未配置'}")
            if asr.app_key:
                print(f"[DEBUG]   - app_key={asr.app_key[:8]}...")
            else:
                print(f"[DEBUG]   ⚠️  警告: AppKey 未配置，可能导致 40000002 错误")
                print(f"[DEBUG]   请在 .env 文件中添加: ALIYUN_APP_KEY=你的AppKey")
        else:
            print(f"[DEBUG] ❌ ASR 配置未加载: access_key_id 为空")
            print(f"[DEBUG]   请检查 .env 文件或环境变量 ALIYUN_ACCESS_KEY_ID")

    # Use Silver Agent specific system prompt
    config.system_prompt = SILVER_SYSTEM_PROMPT

    # Create agent
    agent = SilverAgent(config=config)

    # Print header
    print("=" * 50)
    print("Silver Agent - Senior-friendly phone automation")
    print("=" * 50)
    print(f"Model: {config.model_name}")
    print(f"Base URL: {config.base_url}")
    print(f"Max Steps: {config.max_steps}")
    print(f"Language: {config.lang}")
    print(f"Voice Input: {'Enabled' if config.enable_voice_input else 'Disabled'}")
    print("=" * 50)

    # Run with provided task or enter interactive mode
    if args.task:
        print(f"\n任务: {args.task}\n")
        if config.enable_voice_input:
            result = agent.run_with_voice_input(args.task)
        else:
            result = agent.run(args.task)
        print(f"\n结果: {result}")
    else:
        # Interactive mode
        print("\n进入交互模式。输入 'quit' 退出。\n")

        # 语音模式下，直接交给 SilverAgent 内部的持续语音循环处理，避免在这里忙等打印
        if config.enable_voice_input:
            try:
                # 在 SilverAgent.run_with_voice_input 内部会：
                # - 启动录音与 VAD
                # - 持续监听语音
                # - 识别“退出”等指令后正常结束
                result = agent.run_with_voice_input(None)
                print(f"\n结果: {result}\n")
            except KeyboardInterrupt:
                print("\n\n已中断。再见！")
            except Exception as e:
                print(f"\n错误: {e}\n")
            return

        # 文本交互模式
        while True:
            try:
                task = input("请输入您的任务: ").strip()

                if task and task.lower() in ("quit", "exit", "q", "退出"):
                    print("再见！")
                    break

                if not task:
                    continue

                print()
                result = agent.run(task)
                print(f"\n结果: {result}\n")
                agent.reset()

            except KeyboardInterrupt:
                print("\n\n已中断。再见！")
                break
            except Exception as e:
                print(f"\n错误: {e}\n")


if __name__ == "__main__":
    main()

