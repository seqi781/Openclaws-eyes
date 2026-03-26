# API 参考

## WebSocket 接口 (ws://localhost:7821)

### 推送消息（服务端 → 客户端）

#### `gaze_frame`
每当 OCR 识别完成时推送。

```json
{
  "type": "gaze_frame",
  "ts": 1743000000.123,
  "gaze": {
    "x": 640,
    "y": 400,
    "confidence": 0.85
  },
  "ocr": {
    "text": "识别到的文字内容",
    "confidence": 0.92,
    "region": { "x": 540, "y": 300, "w": 200, "h": 200 },
    "blocks": [
      {
        "text": "文字块",
        "confidence": 0.95,
        "bbox": [[0,0],[100,0],[100,30],[0,30]]
      }
    ]
  }
}
```

#### `status`
服务状态变更时推送。

```json
{
  "type": "status",
  "state": "running",
  "message": "视线追踪已启动"
}
```

状态枚举: `idle` | `calibrating` | `running` | `paused` | `error`

### 控制指令（客户端 → 服务端）

#### 开始校准
```json
{ "type": "command", "cmd": "start_calibration" }
```

#### 暂停/继续
```json
{ "type": "command", "cmd": "pause" }
{ "type": "command", "cmd": "resume" }
```

#### 更新配置
```json
{
  "type": "command",
  "cmd": "set_config",
  "payload": {
    "capture_radius": 200,
    "ocr_fps": 2,
    "min_gaze_confidence": 0.3,
    "ocr_lang": "ch"
  }
}
```

---

## OpenClaw Agent 工具

### `get_gaze_context`

获取用户当前注视区域的 OCR 文本内容。

**参数**:

| 参数 | 类型 | 默认值 | 说明 |
|------|------|--------|------|
| `max_chars` | number | 800 | 返回文字最大字符数 |
| `time_window_secs` | number | 10 | 聚合最近N秒的内容 |

**返回示例**:

成功：
```json
{
  "status": "ok",
  "text": "用户正在阅读的内容...",
  "gaze_confidence": 0.82,
  "captured_at": "2026-03-26T10:30:00Z",
  "region": "屏幕中央偏右"
}
```

无内容：
```json
{
  "status": "no_content",
  "reason": "用户未注视屏幕文字区域"
}
```

服务未运行：
```json
{
  "status": "error",
  "reason": "视线追踪服务未启动，请运行: python src/bridge/gaze_server.py"
}
```

### `get_gaze_status`

查询视线追踪服务状态。

**参数**: 无

**返回示例**:
```json
{
  "connected": true,
  "state": "running",
  "fps": 2,
  "uptime_secs": 3600,
  "buffer_frames": 12
}
```

### `set_gaze_tracking`

暂停或恢复本地视线追踪。

```json
{
  "enabled": false
}
```

### `update_gaze_config`

更新运行中的本地追踪配置。

```json
{
  "capture_radius": 240,
  "min_gaze_confidence": 0.35,
  "ocr_lang": "en",
  "ocr_fps": 1.5
}
```
