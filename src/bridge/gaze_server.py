#!/usr/bin/env python3
"""
GazeServer — WebSocket 服务入口

启动视线追踪 + OCR 流水线，通过 WebSocket 向 OpenClaw 插件推送帧数据。

用法：
    python src/bridge/gaze_server.py [--port 7821] [--debug]
"""

from __future__ import annotations

import argparse
import asyncio
import logging
import sys
from pathlib import Path

# 把项目根目录加入 sys.path
ROOT = Path(__file__).parent.parent.parent
sys.path.insert(0, str(ROOT))

from src.bridge.server import GazeWSServer

logger = logging.getLogger("openclaws-eyes")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Openclaws Eyes 视线追踪服务")
    parser.add_argument("--port", type=int, default=7821, help="WebSocket 端口")
    parser.add_argument("--host", default="localhost", help="监听地址")
    parser.add_argument("--camera", type=int, default=0, help="摄像头设备索引")
    parser.add_argument("--debug", action="store_true", help="启用调试日志")
    parser.add_argument("--lang", default="ch", help="OCR 语言")
    parser.add_argument("--radius", type=int, default=200, help="截图半径（像素）")
    parser.add_argument(
        "--min-confidence",
        type=float,
        default=0.3,
        help="最低视线置信度阈值（0-1）",
    )
    parser.add_argument(
        "--ocr-fps",
        type=float,
        default=2.0,
        help="OCR 采样频率上限",
    )
    return parser.parse_args()


async def main() -> None:
    args = parse_args()

    level = logging.DEBUG if args.debug else logging.INFO
    logging.basicConfig(
        level=level,
        format="%(asctime)s [%(name)s] %(levelname)s %(message)s",
    )

    server = GazeWSServer(
        host=args.host,
        port=args.port,
        camera_index=args.camera,
        ocr_lang=args.lang,
        capture_radius=args.radius,
        min_gaze_confidence=args.min_confidence,
        ocr_fps=args.ocr_fps,
    )

    logger.info(f"启动视线追踪服务：ws://{args.host}:{args.port}")
    await server.run()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\n服务已停止")
