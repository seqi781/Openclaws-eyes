# Openclaws-eyes

> OpenClaw 视线感知插件 — 让 AI 助手"看见"你正在关注的内容

## 概述

**Openclaws-eyes** 是一个 OpenClaw 插件，通过摄像头捕捉用户的视线焦点，结合 PaddleOCR 识别屏幕内容，实时将用户关注的信息注入 OpenClaw 智能体上下文，使 AI 助手无需手动复制粘贴即可理解用户正在阅读或操作的内容。

## 核心能力

| 能力 | 描述 |
|------|------|
| 视线捕捉 | 通过 MediaPipe FaceMesh 估算用户当前注视的屏幕区域 |
| 屏幕 OCR | PaddleOCR 对注视区域截图进行文字识别 |
| 上下文注入 | 将识别结果结构化后推送给 OpenClaw Agent |
| 本地处理 | 所有处理本地完成，不上传原始图像 |

## 快速开始

```bash
# 1. 克隆项目
git clone https://github.com/seqi781/Openclaws-eyes.git
cd Openclaws-eyes

# 2. 创建 Python 3.11 虚拟环境并安装依赖
python3.11 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

# 3. 安装 Node 依赖（OpenClaw 插件端）
npm install

# 4. 启动视线追踪服务
python src/bridge/gaze_server.py --debug

# 5. 在 OpenClaw 中加载插件
# 将本目录路径添加到 OpenClaw 插件配置
```

首次在 macOS 上运行时，请先给启动该命令的宿主进程摄像头权限；如果是从终端启动，就给终端授予摄像头访问权限。

## 架构

```
用户凝视 → 摄像头 → GazeTracker (Python)
                            ↓
                    屏幕区域截图
                            ↓
                    PaddleOCR 识别
                            ↓
                    WebSocket 推送
                            ↓
              OpenClaw Plugin (TypeScript)
                            ↓
                    Agent 上下文注入
```

详见 [设计文档](docs/DESIGN.md)

## 当前版本范围

- 已提供本地 WebSocket 服务、OpenClaw 插件工具、OCR 文本缓冲和基础隐私过滤。
- 视线追踪采用 MediaPipe 启发式映射，适合作为 MVP 骨架，不等同于专用眼动仪精度。
- `get_gaze_context` 在返回 OCR 文本后会清空内存缓冲，避免长时间保留已消费内容。
- 插件内置 `get_gaze_status`、`get_gaze_context`、`set_gaze_tracking`、`update_gaze_config` 四个工具。

## 文档目录

- [设计方案](docs/DESIGN.md) — 完整技术设计
- [API 参考](docs/API.md) — 接口规范
- [开发指南](docs/DEVELOPMENT.md) — 本地开发说明
- [隐私说明](docs/PRIVACY.md) — 数据处理方式

## 许可证

MIT
