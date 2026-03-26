"""
WebSocket server for streaming gaze + OCR frames to the OpenClaw plugin.
"""

from __future__ import annotations

import asyncio
import json
import logging
import time
from typing import Any

from websockets.asyncio.server import ServerConnection, serve

from src.gaze_tracker import GazePoint, GazeTracker
from src.ocr_engine import OCREngine
from src.ocr_engine.screen_capture import ScreenCapture

logger = logging.getLogger("openclaws-eyes.server")


class GazeWSServer:
    """Run the local gaze tracking pipeline and publish results over WebSocket."""

    def __init__(
        self,
        host: str = "localhost",
        port: int = 7821,
        camera_index: int = 0,
        ocr_lang: str = "ch",
        capture_radius: int = 200,
        min_gaze_confidence: float = 0.3,
        ocr_fps: float = 2.0,
    ) -> None:
        self.host = host
        self.port = port
        self.capture_radius = capture_radius
        self.ocr_fps = max(0.5, ocr_fps)
        self._loop: asyncio.AbstractEventLoop | None = None
        self._clients: set[ServerConnection] = set()
        self._tracker = GazeTracker(
            camera_index=camera_index,
            min_confidence=min_gaze_confidence,
        )
        self._ocr = OCREngine(lang=ocr_lang)
        self._capture = ScreenCapture()
        self._queue: asyncio.Queue[GazePoint] = asyncio.Queue(maxsize=4)
        self._state = "idle"
        self._started_at: float | None = None
        self._frame_count = 0
        self._latest_error: str | None = None
        self._last_ocr_at = 0.0

    async def run(self) -> None:
        """Start background workers and serve clients until interrupted."""
        self._loop = asyncio.get_running_loop()
        self._state = "running"
        self._started_at = time.time()
        self._tracker.start_with_error_handler(
            on_gaze=self._enqueue_gaze,
            on_error=self._handle_tracker_error,
        )

        try:
            async with serve(self._handle_client, self.host, self.port):
                logger.info("WebSocket server listening on ws://%s:%s", self.host, self.port)
                await self._broadcast_status("running", "视线追踪服务已启动")
                await self._pipeline_loop()
        finally:
            self._tracker.stop()
            self._state = "idle"

    def _enqueue_gaze(self, gaze: GazePoint) -> None:
        """Push gaze points from the tracker thread into the async pipeline."""
        if self._loop is None:
            return

        self._loop.call_soon_threadsafe(self._push_gaze_nowait, gaze)

    def _push_gaze_nowait(self, gaze: GazePoint) -> None:
        try:
            self._queue.put_nowait(gaze)
        except asyncio.QueueFull:
            try:
                self._queue.get_nowait()
            except asyncio.QueueEmpty:
                pass
            self._queue.put_nowait(gaze)

    def _handle_tracker_error(self, exc: Exception) -> None:
        self._latest_error = str(exc)
        self._state = "error"
        if self._loop is None:
            return
        self._loop.call_soon_threadsafe(
            lambda: asyncio.create_task(self._broadcast_status("error", str(exc)))
        )

    async def _pipeline_loop(self) -> None:
        """Capture screen snippets, run OCR, and publish structured frames."""
        while True:
            gaze = await self._queue.get()
            if self._state != "running":
                continue
            now = time.monotonic()
            min_interval = 1.0 / self.ocr_fps
            if now - self._last_ocr_at < min_interval:
                continue
            try:
                image = self._capture.capture_around(gaze.x, gaze.y, self.capture_radius)
                ocr_result = self._ocr.extract(image)
                self._last_ocr_at = now
                payload = {
                    "type": "gaze_frame",
                    "ts": gaze.timestamp,
                    "gaze": {
                        "x": gaze.x,
                        "y": gaze.y,
                        "confidence": gaze.confidence,
                    },
                    "ocr": {
                        "text": ocr_result.text,
                        "confidence": ocr_result.confidence,
                        "is_empty": ocr_result.is_empty,
                        "region": self._region_for_gaze(gaze),
                        "blocks": [
                            {
                                "text": block.text,
                                "confidence": block.confidence,
                                "bbox": block.bbox,
                            }
                            for block in ocr_result.blocks
                        ],
                    },
                }
                self._frame_count += 1
                await self._broadcast(payload)
            except Exception as exc:
                self._latest_error = str(exc)
                logger.exception("Pipeline error")
                self._state = "error"
                await self._broadcast_status("error", str(exc))

    async def _handle_client(self, websocket: ServerConnection) -> None:
        self._clients.add(websocket)
        await websocket.send(json.dumps(self._status_payload()))

        try:
            async for raw_message in websocket:
                await self._handle_message(raw_message)
                await websocket.send(json.dumps(self._status_payload()))
        finally:
            self._clients.discard(websocket)

    async def _handle_message(self, raw_message: str) -> None:
        try:
            message = json.loads(raw_message)
        except json.JSONDecodeError:
            logger.warning("Ignoring invalid JSON message")
            return

        if message.get("type") != "command":
            return

        command = message.get("cmd")
        if command == "pause":
            self._state = "paused"
            await self._broadcast_status("paused", "视线追踪已暂停")
        elif command == "resume":
            self._state = "running"
            await self._broadcast_status("running", "视线追踪已恢复")
        elif command == "start_calibration":
            await self._broadcast_status("calibrating", "校准流程尚未实现")
        elif command == "set_config":
            payload = message.get("payload", {})
            radius = payload.get("capture_radius")
            if isinstance(radius, int) and radius > 0:
                self.capture_radius = radius
            ocr_lang = payload.get("ocr_lang")
            if isinstance(ocr_lang, str) and ocr_lang:
                self._ocr.set_lang(ocr_lang)
            min_gaze_confidence = payload.get("min_gaze_confidence")
            if isinstance(min_gaze_confidence, (int, float)):
                self._tracker.min_confidence = min(1.0, max(0.0, float(min_gaze_confidence)))
            ocr_fps = payload.get("ocr_fps")
            if isinstance(ocr_fps, (int, float)):
                self.ocr_fps = min(10.0, max(0.5, float(ocr_fps)))
            await self._broadcast_status("running", "配置已更新")

    async def _broadcast_status(self, state: str, message: str) -> None:
        self._state = state
        payload = self._status_payload(message=message)
        await self._broadcast(payload)

    def _status_payload(self, message: str | None = None) -> dict[str, Any]:
        uptime_secs = 0.0
        if self._started_at is not None:
            uptime_secs = max(0.0, time.time() - self._started_at)

        return {
            "type": "status",
            "state": self._state,
            "message": message or self._latest_error or "",
            "fps": round(self._frame_count / uptime_secs, 2) if uptime_secs else 0.0,
            "uptime_secs": round(uptime_secs, 2),
            "buffer_frames": self._queue.qsize(),
        }

    async def _broadcast(self, payload: dict[str, Any]) -> None:
        if not self._clients:
            return

        message = json.dumps(payload, ensure_ascii=False)
        stale_clients: list[ServerConnection] = []

        for client in self._clients:
            try:
                await client.send(message)
            except Exception:
                stale_clients.append(client)

        for client in stale_clients:
            self._clients.discard(client)

    def _region_for_gaze(self, gaze: GazePoint) -> dict[str, int]:
        return {
            "x": max(0, gaze.x - self.capture_radius),
            "y": max(0, gaze.y - self.capture_radius),
            "w": self.capture_radius * 2,
            "h": self.capture_radius * 2,
        }
