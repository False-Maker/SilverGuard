# SilverGuard 开发者速查表

## 🔥 启动命令组合

**最常用 (语音调试)**
```bash
$env:GEEK_MODE="1"; python main.py --voice
```

**连接特定设备**
```bash
python main.py -d emulator-5554 --voice
```

**指定模型 API**
```bash
python main.py --base-url http://localhost:8000/v1 --model local-model
```

**抗噪模式启动**
```bash
python main.py --voice --vad-level 0 --silence-threshold 1200
```

---

## 🐞 ADB 调试常用指令

当设备连接出现问题时使用。

| 命令 | 说明 |
|------|------|
| `adb devices` | 列出连接的设备 |
| `adb kill-server` | 杀掉 ADB 服务 (解决卡死) |
| `adb start-server` | 启动 ADB 服务 |
| `adb shell input tap x y` | 模拟点击坐标 (测试坐标是否准确) |
| `adb shell screencap -p /sdcard/s.png` | 手动测试截图 |
| `adb pull /sdcard/s.png .` | 将截图拉取到电脑 |
| `adb shell dumpsys window | grep mCurrentFocus` | 查看当前活动窗口/App包名 |

---

## 🧪 测试命令组合

使用 `pytest` 进行开发测试。

**运行所有测试**
```bash
python run_tests.py
```

**只运行语音相关测试**
```bash
pytest tests/voice/ -v
```

**只运行配置相关测试**
```bash
pytest tests/config/ -v
```

**生成覆盖率报告**
```bash
pytest --cov=silver_agent --cov-report=term-missing
```

**并行运行 (加速)**
```bash
pytest -n auto
```

---

## 🔧 Git 常用操作

**提交代码**
```bash
git add .
git commit -m "feat: add new voice feature"
git push
```

**忽略权限变更 (防止 chmod 污染)**
```bash
git config core.fileMode false
```

---

## 📝 错误码速查

| 错误特征 | 可能原因 | 解决方案 |
|----------|----------|----------|
| `ConnectionRefusedError` | ADB 未连接 / 端口被占用 | 重启 ADB / 检查线缆 |
| `401 Unauthorized` | API Key 错误 | 检查 `.env` 文件 |
| `VAD Error` / `Audio Error` | 麦克风占用 / 驱动问题 | 检查录音设备权限 |
| `ElementNotFound` | AI 幻觉 / 界面变动 | 重试 / 优化 Prompt |
