# 开发指南

## 环境要求

- Python 3.11
- Node.js 20+
- 摄像头（USB 或内置）
- macOS 12+ / Ubuntu 22.04+（Windows 暂不支持）
- OpenClaw 宿主环境（用于加载 TypeScript 插件）

## 本地开发

### 1. Python 环境

```bash
# 创建虚拟环境
python3.11 -m venv .venv
source .venv/bin/activate

# 安装依赖
pip install -r requirements.txt

# 首次运行 PaddleOCR 会自动下载模型（约 100MB）
python -c "from paddleocr import PaddleOCR; PaddleOCR()"
```

### 2. Node 环境

```bash
# 需要在 OpenClaw monorepo 工作区下使用，或独立安装
npm install

# 编译 TypeScript
npm run build

# 开发模式（watch）
npm run dev
```

### 3. 启动开发服务

```bash
# 终端 1：启动视线追踪后端
python src/bridge/gaze_server.py --port 7821 --debug --ocr-fps 2

# 终端 2：在 OpenClaw 中加载插件（开发模式）
# 参考 OpenClaw 文档配置本地插件路径
```

macOS 注意：
- 首次启动时需要给宿主进程摄像头权限
- 如果你从终端启动服务，请在“系统设置 -> 隐私与安全性 -> 摄像头”里允许该终端访问摄像头

## 目录结构

```
Openclaws-eyes/
├── src/
│   ├── gaze_tracker/
│   │   ├── __init__.py
│   │   ├── tracker.py          # GazeTracker 主类
│   ├── ocr_engine/
│   │   ├── __init__.py
│   │   ├── engine.py           # OCREngine 主类
│   │   └── screen_capture.py   # 屏幕截图工具
│   ├── bridge/
│   │   ├── gaze_server.py      # WebSocket 服务端入口
│   │   └── server.py           # WS 服务逻辑
│   └── plugin/                 # TypeScript OpenClaw插件
│       ├── index.ts            # 插件入口
│       ├── ws_client.ts        # WebSocket 客户端
│       ├── context_buffer.ts   # TS端上下文缓冲区
│       └── tools/
│           ├── get_gaze_context.ts
│           ├── get_gaze_status.ts
│           ├── set_gaze_tracking.ts
│           └── update_gaze_config.ts
├── tests/
│   └── test_ocr_engine.py
├── docs/
├── index.ts                    # 插件入口（OpenClaw规范）
├── openclaw.plugin.json
├── package.json
├── requirements.txt
└── README.md
```

## 测试

```bash
# Python 单元测试
python -m unittest discover -s tests -v

# 插件注册冒烟测试
npm test

# 单独测试 OCR
python -c "
from src.ocr_engine.engine import OCREngine
import PIL.Image
engine = OCREngine()
img = PIL.Image.open('assets/test_image.png')
print(engine.extract(img))
"
```

## 调试

```bash
# 启用详细日志并降低 OCR 采样频率
python src/bridge/gaze_server.py --debug --ocr-fps 1

# 测试 WebSocket 连接
python -c "
import asyncio, websockets, json
async def test():
    async with websockets.connect('ws://localhost:7821') as ws:
        msg = await ws.recv()
        print(json.loads(msg))
asyncio.run(test())
"
```
