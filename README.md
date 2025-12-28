# SilverGuard 🛡️

[![License](https://img.shields.io/badge/license-Apache%202.0-blue.svg)](LICENSE)
[![Python](https://img.shields.io/badge/python-3.8%2B-blue)](https://www.python.org/)
[![Platform](https://img.shields.io/badge/platform-Android%20%7C%20iOS%20%7C%20HarmonyOS-lightgrey)]()

**SilverGuard** 是基于 **Open-AutoGLM** 构建的下一代智能手机代理系统。它不仅仅是一个自动化工具，更是一个具备**多模态感知**、**安全防护**和**情感交互**能力的智能助手。

专为**老年辅助**场景设计，同时为开发者提供强大的**极客调试模式 (Geek Mode)**。

---

## 🏗️ 系统架构

```mermaid
graph TD
    User((用户)) <--> |语音/文本| SilverAgent[SilverGuard Core]
    
    subgraph "SilverGuard Core"
        VAD[VAD 语音活动检测]
        Planner[智能规划器]
        Safety[安全拦截层]
        TUI[Geek TUI 终端]
    end
    
    SilverAgent --> |指令| PhoneAgent[Phone Action Layer]
    
    subgraph "Phone Action Layer"
        Android[Android Driver]
        iOS[iOS Driver]
        Harmony[HarmonyOS Driver]
    end
    
    PhoneAgent --> |ADB/WDA| Device[真机/模拟器]
    Device --> |截图/XML| SilverAgent
```

---

## ✨ 核心特性详解

### 1. 👵 老年友好 (Senior-Friendly)
- **全语音交互**: 集成阿里云/OpenAI ASR，支持方言识别（需配置），无需打字。
- **抗噪语音引擎 (VAD 2.0)**: 独创的 **4.0s 时光回溯缓冲** 与 **Extreme Safe Mode** 即使声音微弱或说话慢半拍，也能完整捕捉指令，彻底告别"听漏头、听丢尾"。
- **安全拦截**: 自动识别转账、删除应用、发送敏感信息等高风险操作，强制二次确认。
- **容错对话**: 当用户表述不清时，耐心引导确认，而非直接报错。

### 2. 💻 极客模式 (Geek Mode)
专为开发者打造的高性能调试环境。通过环境变量 `GEEK_MODE=1` 激活。

- **Rich TUI 终端**: 左侧实时滚动日志，右侧显示 AI 思考过程 (Chain of Thought)。
- **实时性能监控**: 底部状态栏显示 Token 消耗、预估成本和 VAD 状态。
- **并行推理优化**: 在 AI 思考的同时预先抓取屏幕截图，将响应延迟降低 30%+。
- **VAD 动态调优**: 支持运行时调整语音检测灵敏度 (`silence_threshold=150`) 和静音阈值 (`senior_max_silence=2000ms`)。

### 3. 📱 全平台支持
- **Android**: 完美支持 (基于 ADB)。
- **iOS**: 支持 (需配置 WebDriverAgent)。
- **HarmonyOS**: 实验性支持。

### 4. 🧠 增强智能 (Enhanced Intelligence)
- **Hybrid Fast Path**: 混合路由架构。对于"打开微信"等明确指令，**0ms 延迟**直通执行；对于复杂指令，自动无缝切换至大模型深度思考。
- **通用应用启动 (Universal Launch)**: 打破预设限制。Agent 可利用 LLM 知识库，通过包名直接启动任何应用（如新安装的 App），无需人工配置映射。
- **智能交互策略**: 内置针对时间滚轮、数字键盘等复杂控件的优化策略（自动优先使用 Tap 而非 Swipe），彻底解决操作死循环问题。
- **Gemini 3.0 Ready**: 深度适配最新的 Gemini 3.0 Flash 模型，支持通过 `INTENT_TIMEOUT` 动态调整思考时间，适应云端推理延迟。

---

## 🚀 快速开始

### 1. 安装
```bash
# 克隆项目
git clone https://github.com/your-repo/SilverGuard.git
cd SilverGuard

# 创建虚拟环境
python -m venv venv
# Windows: venv\Scripts\activate
# Mac/Linux: source venv/bin/activate

# 安装依赖
pip install -r requirements.txt
```

### 2. 配置
复制模板文件并填入 API Key：
```bash
cp .env.example .env
# 编辑 .env 文件，填入 SILVER_AGENT_API_KEY 和 ALIYUN 配置
```

### 3. 连接设备
确保您的手机已开启 USB 调试模式：
```bash
adb devices
# 应显示: List of devices attached
#          emulator-5554   device
```

### 4. 启动
```bash
# 语音交互模式 (推荐)
python main.py --voice

# 极客模式 (推荐开发者使用)
# Windows PowerShell
$env:GEEK_MODE="1"; python main.py --voice
```

---

## 📚 文档导航

- **[📚 完全指南 (GUIDE.md)](GUIDE.md)**: 包含详细安装步骤、环境配置、VAD 调优原理及故障排除。
- **[⚡ 速查表 (CHEAT_SHEET.md)](CHEAT_SHEET.md)**: 常用命令、快捷键和 ADB 调试指令速查。

## 📝 许可证

基于 Apache 2.0 许可证发布。详见 [LICENSE](LICENSE) 文件。