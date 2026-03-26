"""
GazeTracker — 实时视线估算主类

使用 MediaPipe FaceMesh 从摄像头帧提取虹膜关键点，
经过校准矩阵映射到屏幕坐标。
"""

from __future__ import annotations

import threading
import time
from dataclasses import dataclass
from typing import Callable

import cv2
import numpy as np
import mss


@dataclass
class GazePoint:
    x: int          # 屏幕 X 坐标 (px)
    y: int          # 屏幕 Y 坐标 (px)
    confidence: float  # 估算置信度 0.0~1.0
    timestamp: float   # Unix 时间戳


class GazeTracker:
    """
    摄像头视线追踪器。

    使用方式：
        tracker = GazeTracker(camera_index=0)
        tracker.start(on_gaze=callback)
        # ...
        tracker.stop()
    """

    def __init__(
        self,
        camera_index: int = 0,
        min_confidence: float = 0.3,
    ) -> None:
        self.camera_index = camera_index
        self.min_confidence = min_confidence
        self._running = False
        self._thread: threading.Thread | None = None
        self._calibration_matrix: np.ndarray | None = None
        self._latest_gaze: GazePoint | None = None
        self._smoothed_xy: tuple[float, float] | None = None

    def load_calibration(self, matrix: np.ndarray) -> None:
        """加载外部提供的校准变换矩阵。"""
        self._calibration_matrix = matrix

    def start(self, on_gaze: Callable[[GazePoint], None] | None = None) -> None:
        """启动视线追踪后台线程。"""
        self.start_with_error_handler(on_gaze=on_gaze, on_error=None)

    def start_with_error_handler(
        self,
        on_gaze: Callable[[GazePoint], None] | None = None,
        on_error: Callable[[Exception], None] | None = None,
    ) -> None:
        """启动视线追踪后台线程，并在后台异常时回调。"""
        if self._running:
            return
        self._running = True
        self._thread = threading.Thread(
            target=self._run_loop_guard,
            args=(on_gaze, on_error),
            daemon=True,
        )
        self._thread.start()

    def stop(self) -> None:
        """停止视线追踪。"""
        self._running = False
        if self._thread:
            self._thread.join(timeout=2.0)
            self._thread = None

    def get_gaze_point(self) -> GazePoint | None:
        """返回最新的视线坐标，无结果时返回 None。"""
        return self._latest_gaze

    def _run_loop_guard(
        self,
        on_gaze: Callable[[GazePoint], None] | None,
        on_error: Callable[[Exception], None] | None,
    ) -> None:
        try:
            self._run_loop(on_gaze)
        except Exception as exc:
            self._running = False
            if on_error is not None:
                on_error(exc)
            else:
                raise

    def _run_loop(self, on_gaze: Callable[[GazePoint], None] | None) -> None:
        """后台采集循环（在独立线程中运行）。"""
        try:
            import mediapipe as mp  # type: ignore
        except ImportError as exc:
            raise RuntimeError(
                "缺少 mediapipe 依赖，无法启动视线追踪，请先运行: pip install -r requirements.txt"
            ) from exc
        if not hasattr(mp, "solutions"):
            version = getattr(mp, "__version__", "unknown")
            raise RuntimeError(
                f"当前 mediapipe 版本 {version} 不兼容 FaceMesh solutions API，请安装 requirements.txt 中指定的兼容版本。"
            )

        mp_face_mesh = mp.solutions.face_mesh
        cap = cv2.VideoCapture(self.camera_index)
        if not cap.isOpened():
            raise RuntimeError(f"无法打开摄像头设备 {self.camera_index}")

        with mp_face_mesh.FaceMesh(
            max_num_faces=1,
            refine_landmarks=True,  # 启用虹膜关键点
            min_detection_confidence=0.5,
            min_tracking_confidence=0.5,
        ) as face_mesh:
            while self._running and cap.isOpened():
                ret, frame = cap.read()
                if not ret:
                    time.sleep(0.01)
                    continue

                rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                results = face_mesh.process(rgb)

                gaze = self._estimate_gaze(results, frame.shape)
                if gaze and gaze.confidence >= self.min_confidence:
                    self._latest_gaze = gaze
                    if on_gaze:
                        on_gaze(gaze)

        cap.release()

    def _estimate_gaze(self, results: object, frame_shape: tuple[int, ...]) -> GazePoint | None:
        """
        从 FaceMesh 结果估算屏幕注视坐标。

        使用虹膜中心关键点（左: 468-472, 右: 473-477）计算视线方向，
        再通过校准矩阵映射到屏幕坐标。
        """
        try:
            face_landmarks = getattr(results, "multi_face_landmarks", None)
            if not face_landmarks:
                return None

            landmarks = face_landmarks[0].landmark
            left_eye = self._extract_eye_features(landmarks, 33, 133, 159, 145, 468)
            right_eye = self._extract_eye_features(landmarks, 362, 263, 386, 374, 473)
            if left_eye is None or right_eye is None:
                return None

            left_ratio_x, left_ratio_y, left_open = left_eye
            right_ratio_x, right_ratio_y, right_open = right_eye

            ratio_x = (left_ratio_x + right_ratio_x) / 2.0
            ratio_y = (left_ratio_y + right_ratio_y) / 2.0
            openness = (left_open + right_open) / 2.0
            if openness < 0.08:
                return None

            screen_x, screen_y = self._map_to_screen(ratio_x, ratio_y)
            confidence = min(0.95, max(0.35, openness * 3.0))

            return GazePoint(
                x=screen_x,
                y=screen_y,
                confidence=confidence,
                timestamp=time.time(),
            )
        except Exception:
            return None

    def _extract_eye_features(
        self,
        landmarks: list[object],
        outer_idx: int,
        inner_idx: int,
        upper_idx: int,
        lower_idx: int,
        iris_idx: int,
    ) -> tuple[float, float, float] | None:
        outer = landmarks[outer_idx]
        inner = landmarks[inner_idx]
        upper = landmarks[upper_idx]
        lower = landmarks[lower_idx]
        iris = landmarks[iris_idx]

        width = abs(inner.x - outer.x)
        height = abs(lower.y - upper.y)
        if width <= 1e-6 or height <= 1e-6:
            return None

        min_x = min(outer.x, inner.x)
        min_y = min(upper.y, lower.y)
        ratio_x = (iris.x - min_x) / width
        ratio_y = (iris.y - min_y) / height
        openness = height / max(width, 1e-6)
        return ratio_x, ratio_y, openness

    def _map_to_screen(self, ratio_x: float, ratio_y: float) -> tuple[int, int]:
        screen_w, screen_h = self._screen_size()
        ratio_x = max(0.0, min(1.0, (ratio_x - 0.3) / 0.4))
        ratio_y = max(0.0, min(1.0, (ratio_y - 0.2) / 0.6))
        raw_x = ratio_x * screen_w
        raw_y = ratio_y * screen_h

        if self._calibration_matrix is not None:
            point = np.array([raw_x, raw_y, 1.0], dtype=float)
            mapped = self._calibration_matrix @ point
            raw_x, raw_y = float(mapped[0]), float(mapped[1])

        if self._smoothed_xy is None:
            self._smoothed_xy = (raw_x, raw_y)
        else:
            prev_x, prev_y = self._smoothed_xy
            self._smoothed_xy = (
                prev_x * 0.7 + raw_x * 0.3,
                prev_y * 0.7 + raw_y * 0.3,
            )

        smoothed_x, smoothed_y = self._smoothed_xy
        return (
            int(max(0, min(screen_w - 1, smoothed_x))),
            int(max(0, min(screen_h - 1, smoothed_y))),
        )

    def _screen_size(self) -> tuple[int, int]:
        try:
            with mss.mss() as sct:
                monitor = sct.monitors[1]
                return int(monitor["width"]), int(monitor["height"])
        except Exception:
            return 1920, 1080
