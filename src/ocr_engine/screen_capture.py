"""
ScreenCapture — 跨平台屏幕区域截图工具
"""

from __future__ import annotations

import PIL.Image
import mss


class ScreenCapture:
    """围绕注视坐标截取屏幕区域。"""

    def __init__(self) -> None:
        self._sct = mss.mss()

    def capture_around(
        self,
        gaze_x: int,
        gaze_y: int,
        radius: int = 200,
    ) -> PIL.Image.Image:
        """
        截取以 (gaze_x, gaze_y) 为中心、半径为 radius 的区域。

        Args:
            gaze_x: 注视点屏幕 X 坐标
            gaze_y: 注视点屏幕 Y 坐标
            radius: 截图半径（像素）

        Returns:
            PIL.Image 截图
        """
        monitor = {
            "left": max(0, gaze_x - radius),
            "top": max(0, gaze_y - radius),
            "width": radius * 2,
            "height": radius * 2,
        }
        screenshot = self._sct.grab(monitor)
        return PIL.Image.frombytes(
            "RGB",
            screenshot.size,
            screenshot.bgra,
            "raw",
            "BGRX",
        )
