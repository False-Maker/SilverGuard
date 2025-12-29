# SilverGuard v2.0 🛡️

[![License](https://img.shields.io/badge/license-Apache%202.0-blue.svg)](LICENSE)
[![Python](https://img.shields.io/badge/python-3.10%2B-blue)](https://www.python.org/)
[![GLM-Realtime](https://img.shields.io/badge/GLM-Realtime-purple)](https://open.bigmodel.cn/)

> **下一代智能手机代理系统** —— 懂老人、更懂开发者的 AI 助手。

**SilverGuard v2.0** 不仅仅是一个语音助手，它是一个基于 **GLM-Realtime** 和 **AutoGLM** 的全栈手机操控方案。它将最新的端到端语音技术与严谨的工程落地相结合，既为老年人提供温暖的陪伴，也为开发者提供极致透明的调试体验。

---

## ✨ 核心特色

### 1. 🚀 极致响应 (Hybrid Architecture)
我们采用了独特的 **"快慢双通道"** 架构，兼顾速度与智能：
- **⚡ Fast Path (0ms 延迟)**: 对于 "返回"、"回到桌面"、"上滑" 等基础高频指令，绕过大模型直接本地执行，零等待。
- **🧠 AI Reasoning**: 对于 "帮我点一份外卖" 等复杂任务，无缝切换至 GLM-Realtime 大模型进行深度推理和多步规划。

### 2. 💻 可视化极客模式 (Geek Mode)
专为开发者打造的 **Linear Console** 界面，让每一次交互都清晰可见。不再面对黑盒。

- **🟩 绿色面板**: 实时显示用户的语音转录内容。
- **🟦 青色面板**: AI 的最终回复内容。
- **🟪 洋红面板**: 系统正在执行的手机操作指令。
- **📝 线性日志**: 实时流动的系统日志，包含 VAD 状态、WebSocket 通信和错误追踪。

> *终端效果预览：*
> ```text
> ╭────────────────── 👤 User Speaking ──────────────────╮
> │ 打开拼多多                                           │
> ╰──────────────────────────────────────────────────────╯
> [10:23:45] 🚀 Fast Path Triggered
> ╭────────────────── 📱 Action: Launch ─────────────────╮
> │ Launching app 'com.xunmeng.pinduoduo'                │
> ╰──────────────────────────────────────────────────────╯
> [10:23:46] 🤖 AI Response: 已经为您打开了拼多多
> ```

### 3. 🛡️ 银发级安全防护 (Safety First)
老年人是电信诈骗的高危人群。SilverGuard 内置了**双重安全锁**：
- **高风险检测**: 自动识别 "转账"、"删除应用"、"验证码" 等敏感意图。
- **强制确认机制**: 遇到高风险操作时，AI 会被强制挂起，必须由用户明确口头或物理确认（输入 `Y`）才能继续。

### 4. 🔊 真实情感交互
基于端到端 (End-to-End) 语音模型，支持：
- **实时打断**: 你可以随时打断 AI 的说话，它会像真人一样立即停下并倾听。
- **情绪感知**: 根据对话内容自动调整语气，或是温暖关怀，或是干练专业。

---

## 🏗️ 系统架构

```mermaid
graph TD
    User((用户)) <--> |实时语音流| RealtimeClient[GLM-Realtime Client]
    
    subgraph "SilverGuard Core"
        RealtimeClient -- 意图分流 --> Router{Hybrid Router}
        Router -- 简单指令 --> FastPath[本地快速通道]
        Router -- 复杂任务 --> Planner[AI 规划器]
        
        Planner --> Safety[安全拦截层]
        FastPath --> Executor[执行器]
        Safety --> Executor
    end
    
    Executor --> |ADB| Device[Android 设备]
    Device --> |反馈| RealtimeClient
```

---

## 🚀 快速开始

### 1. 准备工作
- **Python**: 3.10 或更高版本
- **Android 设备**: 开启 USB 调试模式
- **API Key**: 智谱 AI 开放平台的 API Key

### 2. 安装
```bash
git clone https://github.com/your-repo/SilverGuard.git
cd SilverGuard
pip install -r requirements.txt
```

### 3. 配置
复制配置文件并填入 Key：
```bash
# Windows PowerShell
copy .env.example .env
# 打开 .env 填入 SILVER_AGENT_API_KEY
```

### 4. 启动
```bash
python main_v2.py
```

---

## 📚 更多文档

- **[📖 完全指南 (GUIDE.md)](GUIDE.md)**: 详细的配置参数、调试技巧和故障排除。
- **[⌨️ 开发文档](docs/)**: 如果您想参与贡献，请查阅开发文档。

## 📝 许可证

Apache 2.0 License