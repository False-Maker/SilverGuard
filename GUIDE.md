# SilverGuard 完全指南

本文档提供从环境搭建到高级调试的完整指导。

## 📋 目录
1. [环境搭建详解](#1-环境搭建详解)
2. [配置全解](#2-配置全解)
3. [启动模式与使用](#3-启动模式与使用)
4. [极客模式 (Geek Mode)](#4-极客模式-geek-mode)
5. [故障排除](#5-故障排除)

---

## 1. 环境搭建详解

### 基础要求
- **操作系统**: Windows 10/11, macOS, Linux
- **Python**: 3.8 - 3.11 (推荐 3.10)
- **ADB**: Android Debug Bridge

### ADB 安装指南
ADB 是连接 Android 手机的关键工具。

- **Windows**: 下载 [SDK Platform-Tools](https://developer.android.com/studio/releases/platform-tools)，解压并将文件夹路径添加到系统环境变量 `Path` 中。
- **macOS**: `brew install android-platform-tools`
- **Linux**: `sudo apt install adb`

验证安装：
```bash
adb version
# Android Debug Bridge version 1.0.41...
```

### 手机设置
1. 进入 **设置 -> 关于手机**，连续点击 **版本号** 7次开启开发者模式。
2. 进入 **设置 -> 系统 -> 开发者选项**。
3. 开启 **USB 调试**。
4. (小米/国产手机) 开启 **USB 安装** 和 **USB 调试(安全设置)**以允许模拟点击。

---

## 2. 配置全解

所有配置均位于 `.env` 文件中。请参考 `.env.example` 创建。

### 语音识别 (ASR)配置
SilverGuard 强烈推荐使用 **阿里云智能语音交互 (NLS)**，因为其低延迟和对中文方言的良好支持。

1. 登录 [阿里云 NLS 控制台](https://nls-portal.console.aliyun.com/)。
2. 创建新项目，获取 **App Key**。
3. 在 [AccessKey 管理](https://ram.console.aliyun.com/manage/ak) 获取 **AccessKey ID** 和 **Secret**。
4. 填入 `.env`:
   ```ini
   SILVER_ASR_PROVIDER="aliyun"
   ALIYUN_ACCESS_KEY_ID="xxx"
   ALIYUN_ACCESS_KEY_SECRET="xxx"
   ALIYUN_APP_KEY="xxx"
   ```

### 离线 ASR (实验性)
如果无法连接云端，可配置本地模型（需单独下载模型文件）：
```ini
SILVER_ASR_PROVIDER="sherpa"
# 需在 config.py 中指定模型路径
```

---

## 3. 启动模式与使用

| 模式 | 命令 | 适用场景 |
|------|------|----------|
| **文本单任务** | `python main.py "打开微信"` | 快速测试单个指令 |
| **语音模式** | `python main.py --voice` | 体验真实的老年交互 |
| **交互文本** | `python main.py` | 键盘输入连续对话 |

### 命令行参数
- `--device-id [ID]`: 指定设备。当有多台设备连接时（如一台真机 + 一个模拟器），必须指定。
- `--quiet`: 静默模式，减少终端输出。
- `--lang [cn/en]`: 强制指定系统语言。

---

## 4. 极客模式 (Geek Mode)

专为开发者设计的增强交互界面。

### 激活
设置环境变量 `GEEK_MODE=1`。

### TUI 界面详解
- **Header**: 显示当前模型、设备 ID、VAD 状态 (Listening/Thinking)。
- **Left Panel (Logs)**: 实时系统日志，包含 ADB 通信、ASR 识别结果。
- **Right Panel (Thought)**: AI 的思维链 (Chain of Thought)。你可以看到 AI 是如何一步步规划操作的。
- **Footer**: Token 消耗统计。
  - `Prompt Tokens`: 输入 Token 数。
  - `Completion Tokens`: 输出 Token 数。
  - `Cost`: 基于当前模型费率的预估成本 (人民币)。

### VAD 调优指南
语音活动检测 (VAD) 决定了 AI 何时开始听，何时认为你说完了。

**参数配置**:
- `--vad-level [0-3]`: 灵敏度。
  - `0`: 最迟钝，抗噪最强，可能漏掉轻声细语。
  - `3`: 最灵敏，可能把呼吸声误判为语音。
  - **推荐**: `1` (默认) 或 `2`。
  
- `--silence-threshold [0-32767]`: 静音阈值。
  - 声音振幅低于此值被视为静音。
  - 如果环境嘈杂，调高此值 (例如 `800` 或 `1000`)。
  - 如果环境安静，`500` 即可。

**调优命令示例**:
```bash
# 在嘈杂的咖啡厅调试
python main.py --voice --vad-level 1 --silence-threshold 1000
```

---

## 5. 故障排除

### Q: 报错 `ModuleNotFoundError`
**A**: 确保已激活虚拟环境。
```bash
# Windows
venv\Scripts\activate
# Mac
source venv/bin/activate
```

### Q: 报错 `adb server version (41) doesn't match this client (39)`
**A**: 系统里有多个 adb 版本冲突。
1. 运行 `where adb` (Windows) 或 `which adb` (Mac/Linux) 找出所有 adb。
2. 确保环境变量 Path 指向最新的 adb。
3. `adb kill-server` 然后 `adb start-server`。

### Q: 语音识别一直没反应
**A**: 
1. 检查麦克风权限。
2. 观察 Geek Mode 下的 VAD 状态。如果一直不显示 Listening，可能是麦克风输入问题。
3. 检查 `.env` 中的阿里云 Key 是否欠费或输错。

### Q: AI 操作了错误的元素
**A**: 
1. 使用 Geek Mode 观察 Right Panel 的思考过程。
2. 可能是界面 XML 解析不准确，或者元素描述有歧义。
3. 尝试用更明确的语言描述（例如："点击右下角的确认按钮"）。
