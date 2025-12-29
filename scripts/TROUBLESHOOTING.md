# SilverGuard 端到端测试问题排查

## 问题分析

### 问题 1: 语音转录失败

**现象**:
```
⚠️ 语音转录失败！用户的语音未能被正确识别。
⚠️ 语音识别失败，请重新说一次
```

**可能原因**:
1. 音频输入质量差（音量过低、噪音过大）
2. 说话时间过短（VAD 未能正确检测语音边界）
3. 网络问题导致音频传输失败
4. 使用了方言或不清晰的发音

**解决方案**:
- [ ] 运行诊断脚本: `python scripts/diagnose_audio.py`
- [ ] 确保麦克风音量足够（系统设置中调整）
- [ ] 说话更清晰、停顿更明显
- [ ] 调整 `.env` 中的 `SILENCE_THRESHOLD=800`（增加静音检测阈值）

---

### 问题 2: Unknown event type 警告

**现象**:
```
⚠️ Unknown event type: conversation.created
⚠️ Unknown event type: rate_limits.updated
⚠️ Unknown event type: response.output_item.added
⚠️ Unknown event type: response.content_part.added
```

**分析**:
这些是 GLM-Realtime API 返回的事件，但代码中没有处理。这些警告不影响功能，但会产生噪音日志。

**是否需要修复**: ⚠️ 低优先级（不影响功能，仅影响日志清洁度）

---

### 问题 3: 场景2卡住

**现象**: 
系统在场景2停止响应

**可能原因**:
1. 语音转录失败后，状态机未正确恢复
2. 等待用户输入但 VAD 未检测到新的语音

**解决方案**:
- 语音转录失败后，系统会提示"请重新说一次"
- 需要重新清晰地说话，触发新的语音输入

---

## 快速修复指南

### 步骤 1: 诊断音频问题
```bash
python scripts/diagnose_audio.py
```

### 步骤 2: 调整 VAD 配置
编辑 `.env` 文件:
```env
# 增加静音阈值，让系统更容易检测到语音结束
SILENCE_THRESHOLD=800

# 或者降低 VAD 灵敏度
VAD_SENSITIVITY=0
```

### 步骤 3: 重新测试
使用以下技巧:
- ✅ 说话要清晰、语速适中
- ✅ 每句话之间停顿 1-2 秒
- ✅ 避免背景噪音
- ✅ 麦克风距离嘴巴 10-20cm

---

## 测试建议

**简化测试场景**:
1. 先测试简单对话（"你好"）
2. 确认语音识别正常后再测试复杂场景
3. 如果持续失败，考虑使用文字输入模式进行测试

**调试模式**:
可以临时修改 `main_v2.py` 中的日志级别来查看更多信息:
```python
logger.setLevel(logging.DEBUG)  # 第89行
```
