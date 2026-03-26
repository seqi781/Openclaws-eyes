# Openclaws-eyes 技术设计文档

**版本**: 0.1.0
**日期**: 2026-03-26
**状态**: MVP

---

## 1. 背景与目标

### 1.1 问题陈述

OpenClaw 智能体目前只能感知用户主动输入的内容。用户在阅读网页、文档、终端输出时，需要手动复制内容才能让 AI 理解上下文，这造成了严重的交互摩擦。

### 1.2 目标

构建一个插件，让 OpenClaw 能够：
1. **被动感知** — 无需用户操作，自动捕捉其正在阅读的内容
2. **精准定位** — 通过视线追踪锁定用户实际关注的区域（而非整个屏幕）
3. **语义提取** — OCR 识别文字并结构化，过滤噪声
4. **智能注入** — 将上下文以合适的方式注入 Agent，避免污染对话

### 1.3 非目标

- 不录制视频或存储图像
- 不支持多显示器复杂布局（v1 阶段）
- 不做情绪/疲劳分析

---

## 2. 系统架构

### 2.1 总体架构

```
┌─────────────────────────────────────────────────────────────┐
│                        用户工作站                            │
│                                                              │
│  ┌──────────┐    ┌────────────────────────────────────────┐ │
│  │          │    │         Python 后端进程                  │ │
│  │  摄像头   │───▶│  GazeTracker  →  ScreenCapture         │ │
│  │  (USB/   │    │      ↓                  ↓              │ │
│  │  内置)   │    │  注视坐标(x,y)    区域截图 PIL.Image     │ │
│  └──────────┘    │                   ↓                    │ │
│                  │              PaddleOCR                  │ │
│                  │                   ↓                    │ │
│                  │           OCR Result JSON               │ │
│                  │                   ↓                    │ │
│                  │          GazeServer (WS :7821)          │ │
│                  └────────────────────────────────────────┘ │
│                                  ↕ WebSocket                │
│  ┌──────────────────────────────────────────────────────┐   │
│  │              OpenClaw 进程                            │   │
│  │                                                      │   │
│  │  Plugin(TS): eyes-plugin ──▶ registerTool            │   │
│  │      ↓                          ↓                   │   │
│  │  WS Client                  "get_gaze_context"      │   │
│  │      ↓                     (Agent 调用此工具)        │   │
│  │  接收 OCR 帧                     ↓                   │   │
│  │  ContextBuffer              返回结构化上下文          │   │
│  └──────────────────────────────────────────────────────┘   │
└─────────────────────────────────────────────────────────────┘
```

### 2.2 数据流

```
Frame N:
  摄像头帧 (30fps)
    → GazeEstimator → (gaze_x, gaze_y) 屏幕坐标
    → ScreenCapture.crop(gaze_x, gaze_y, radius=200px)
    → PaddleOCR.ocr(crop_image)
    → {"text": "...", "confidence": 0.95, "region": {...}}
    → ContextBuffer.push(frame)  ← 保留最近 N 帧

Agent 查询时:
  get_gaze_context(max_chars=1000)
    → ContextBuffer.summarize()
    → 返回去重、合并后的文本上下文
```

---

## 3. 模块设计

### 3.1 GazeTracker (`src/gaze_tracker/`)

**职责**: 从摄像头实时估算用户注视的屏幕坐标。

**技术选型对比**:

| 方案 | 精度 | 延迟 | 依赖复杂度 | 选择 |
|------|------|------|-----------|------|
| MediaPipe FaceMesh + 启发式映射 | 中 (~100px) | 低 | 低 | ✅ 当前实现 |
| GazeML (深度学习) | 高 (~50px) | 中 | 高 | 后续方向 |
| 专用眼动仪 SDK | 极高 (~10px) | 极低 | 硬件依赖 | 可选 |
| WebGazer.js (浏览器) | 低 | 高 | 无 | 备选 |

**当前实现**: MediaPipe FaceMesh → 提取虹膜关键点 → 启发式映射到屏幕坐标 → 平滑输出

```python
# 核心接口
class GazeTracker:
    def start(self) -> None: ...
    def stop(self) -> None: ...
    def get_gaze_point(self) -> tuple[int, int] | None:
        """返回 (screen_x, screen_y)，无法估算时返回 None"""
```

**校准流程**: 仓库当前仅预留外部矩阵加载接口，未内置完整校准 UI。

### 3.2 OCR Engine (`src/ocr_engine/`)

**职责**: 对给定屏幕区域截图执行 OCR，返回结构化文本。

**技术**: PaddleOCR v4（PP-OCRv4），支持中英文混合识别。

```python
class OCREngine:
    def __init__(self, lang: str = "ch"):
        self.ocr = PaddleOCR(use_angle_cls=True, lang=lang, use_gpu=False)

    def extract(self, image: PIL.Image) -> OCRResult:
        """
        返回:
          OCRResult:
            text: str           # 合并后的全文
            blocks: list[Block] # 每个文字块的坐标和置信度
            confidence: float   # 平均置信度
        """
```

**性能目标**: 单次 OCR 识别 < 300ms（CPU，200x200px 区域）

**过滤策略**:
- 置信度 < 0.7 的结果丢弃
- 少于 3 个字符的块丢弃
- 重复内容（与上一帧相比 Jaccard 相似度 > 0.9）跳过

### 3.3 Bridge / GazeServer (`src/bridge/`)

**职责**: Python 后端与 OpenClaw 插件之间的 IPC 通道。

**协议**: WebSocket，端口 7821（可配置）

**消息格式**:

```jsonc
// 服务端 → 客户端（推送帧）
{
  "type": "gaze_frame",
  "ts": 1743000000.123,
  "gaze": {"x": 640, "y": 400, "confidence": 0.85},
  "ocr": {
    "text": "识别到的文字内容",
    "confidence": 0.92,
    "region": {"x": 540, "y": 300, "w": 200, "h": 200}
  }
}

// 客户端 → 服务端（控制指令）
{
  "type": "command",
  "cmd": "start_calibration" | "pause" | "resume" | "set_config",
  "payload": {}
}

// 服务端 → 客户端（状态变更）
{
  "type": "status",
  "state": "running" | "calibrating" | "paused" | "error",
  "message": "..."
}
```

### 3.4 OpenClaw Plugin (`src/plugin/`)

**职责**: 作为 OpenClaw 扩展，暴露工具供 Agent 调用。

**插件入口**: `index.ts`

**注册工具**:

#### `get_gaze_context`

Agent 主动调用，获取当前用户关注内容的文字摘要。

```typescript
{
  name: "get_gaze_context",
  description: "获取用户当前正在注视的屏幕内容（OCR 文字）。当用户提到'这个'、'这里'、'刚才看到的'时调用此工具。",
  parameters: {
    max_chars: { type: "number", default: 800, description: "返回文字的最大字符数" },
    time_window_secs: { type: "number", default: 10, description: "聚合最近N秒的注视内容" }
  }
}
```

#### `get_gaze_status`

查询视线追踪服务状态。

```typescript
{
  name: "get_gaze_status",
  description: "检查视线追踪服务是否运行正常",
  parameters: {}
}
```

**ContextBuffer 设计**:

```typescript
// 内存环形缓冲区，保留最近 60 帧（约 2 秒）
class ContextBuffer {
  push(frame: GazeFrame): void
  query(windowSecs: number): string  // 去重合并文本
  clear(): void
}
```

---

## 4. 隐私与安全设计

### 4.1 原则

- **最小数据**: 只存储 OCR 文本，不存储图像
- **本地处理**: 摄像头数据不离开本机
- **用户控制**: 可随时暂停/停止追踪
- **透明指示**: 追踪激活时有明显状态指示

### 4.2 敏感内容过滤

以下内容在 OCR 后自动脱敏：
- 密码框内容（检测到 `password` 输入框特征时跳过）
- 信用卡号（正则匹配后替换为 `[CARD_NUMBER]`）
- 屏幕锁定/遮挡状态时暂停采集

### 4.3 数据生命周期

```
摄像头帧 → (内存处理) → 丢弃原始图像
OCR文本 → ContextBuffer (内存, 最多60条) → `get_gaze_context` 消费后清空
不写入磁盘，不发送网络
```

---

## 5. 接口与集成

### 5.1 OpenClaw Plugin API 使用

```typescript
// index.ts
export default function register(api: OpenClawPluginApi) {
  const buffer = new ContextBuffer();
  const wsClient = new GazeWSClient("ws://localhost:7821", buffer);

  api.registerTool(
    (ctx) => createGetGazeContextTool(buffer),
    { optional: true }
  );

  api.registerTool(
    (ctx) => createGetGazeStatusTool(wsClient),
    { optional: true }
  );
}
```

### 5.2 openclaw.plugin.json

```json
{
  "id": "eyes",
  "name": "Openclaws Eyes",
  "description": "视线感知插件：通过摄像头和OCR让Agent了解用户正在关注的屏幕内容",
  "configSchema": {
    "type": "object",
    "properties": {
      "gazeServerPort": {
        "type": "number",
        "default": 7821,
        "description": "视线追踪服务 WebSocket 端口"
      },
      "enabled": {
        "type": "boolean",
        "default": true,
        "description": "是否启用视线追踪"
      },
      "ocrLang": {
        "type": "string",
        "default": "ch",
        "description": "OCR 语言（ch/en/japan等）"
      }
    }
  }
}
```

---

## 6. 开发路线图

### v0.1 — MVP（当前目标）

- [x] 项目结构初始化
- [ ] GazeTracker: MediaPipe FaceMesh 视线估算
- [ ] 9 点屏幕校准流程
- [ ] PaddleOCR 区域截图识别
- [ ] WebSocket 服务端 (Python)
- [ ] OpenClaw 插件骨架 (TypeScript)
- [ ] `get_gaze_context` 工具实现
- [ ] 基础测试覆盖

### v0.2 — 稳定性

- [ ] 自动重连机制
- [ ] 敏感内容过滤
- [ ] 性能优化（OCR 异步队列）
- [ ] 多语言 OCR 支持
- [ ] 系统托盘状态指示器

### v0.3 — 增强

- [ ] GazeML 深度学习模型替换
- [ ] 注视热图可视化（调试用）
- [ ] 上下文相关性排序
- [ ] 与 OpenClaw memory 插件集成

---

## 7. 技术依赖

### Python 后端

```
mediapipe >= 0.10.0       # FaceMesh 人脸关键点
paddleocr >= 2.7.0        # OCR 引擎
paddlepaddle >= 2.5.0     # PaddlePaddle 框架
pillow >= 10.0.0          # 图像处理
mss >= 9.0.0              # 跨平台屏幕截图
websockets >= 12.0        # WebSocket 服务端
numpy >= 1.24.0           # 数值计算
opencv-python >= 4.8.0    # 图像处理
```

### Node / TypeScript

```
typescript >= 5.0
ws >= 8.0                 # WebSocket 客户端
openclaw (workspace:*)    # OpenClaw 插件 API
```

---

## 8. 关键风险与缓解

| 风险 | 影响 | 缓解措施 |
|------|------|----------|
| 视线估算精度低 | Agent 获取错误上下文 | 置信度阈值过滤；增加采集区域半径 |
| OCR 延迟高 | 上下文滞后 | 异步处理；仅在注视稳定时触发 |
| 摄像头访问失败 | 插件无法工作 | 优雅降级；工具返回错误说明 |
| 内存增长 | 长时间运行崩溃 | 环形缓冲区限制大小 |
| 隐私敏感内容泄漏 | 安全问题 | 敏感区域检测 + 内容正则脱敏 |
