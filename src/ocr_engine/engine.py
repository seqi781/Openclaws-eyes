"""
OCREngine — PaddleOCR 封装

对截取的屏幕区域执行文字识别，返回结构化文本。
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    import PIL.Image


@dataclass
class TextBlock:
    text: str
    confidence: float
    bbox: list[list[int]]  # [[x1,y1],[x2,y2],[x3,y3],[x4,y4]]


@dataclass
class OCRResult:
    text: str                           # 合并后的全文
    blocks: list[TextBlock] = field(default_factory=list)
    confidence: float = 0.0             # 平均置信度
    is_empty: bool = False


class OCREngine:
    """
    PaddleOCR 引擎封装。

    使用方式：
        engine = OCREngine(lang="ch")
        result = engine.extract(pil_image)
        print(result.text)
    """

    def __init__(
        self,
        lang: str = "ch",
        min_confidence: float = 0.7,
        min_text_len: int = 2,
    ) -> None:
        self.lang = lang
        self.min_confidence = min_confidence
        self.min_text_len = min_text_len
        self._ocr = None  # 延迟初始化

    def set_lang(self, lang: str) -> None:
        if not lang or lang == self.lang:
            return
        self.lang = lang
        self._ocr = None

    def _get_ocr(self):
        if self._ocr is None:
            from paddleocr import PaddleOCR  # type: ignore
            self._ocr = PaddleOCR(
                use_angle_cls=True,
                lang=self.lang,
                use_gpu=False,
                show_log=False,
            )
        return self._ocr

    def extract(self, image: "PIL.Image.Image") -> OCRResult:
        """
        对图像执行 OCR，返回过滤后的结构化结果。

        Args:
            image: PIL.Image 对象（屏幕截图区域）

        Returns:
            OCRResult 包含合并文本和各文字块信息
        """
        import numpy as np

        img_array = np.array(image)
        ocr = self._get_ocr()
        raw_result = ocr.ocr(img_array, cls=True)

        if not raw_result or not raw_result[0]:
            return OCRResult(text="", is_empty=True)

        blocks: list[TextBlock] = []
        for line in raw_result[0]:
            if line is None:
                continue
            bbox, (text, conf) = line
            sanitized = self._sanitize_text(text)
            if sanitized is None:
                continue
            if conf < self.min_confidence:
                continue
            if len(sanitized) < self.min_text_len:
                continue
            blocks.append(TextBlock(
                text=sanitized,
                confidence=conf,
                bbox=bbox,
            ))

        if not blocks:
            return OCRResult(text="", is_empty=True)

        merged_text = " ".join(b.text for b in blocks)
        avg_conf = sum(b.confidence for b in blocks) / len(blocks)

        return OCRResult(
            text=merged_text,
            blocks=blocks,
            confidence=avg_conf,
            is_empty=False,
        )

    def _sanitize_text(self, text: str) -> str | None:
        normalized = re.sub(r"\s+", " ", text).strip()
        if not normalized:
            return None

        if self._looks_like_masked_secret(normalized):
            return None

        normalized = self._redact_sensitive_numbers(normalized)
        return normalized

    def _looks_like_masked_secret(self, text: str) -> bool:
        masked_chars = set("*•●")
        if len(text) < 4:
            return False
        return all(char in masked_chars for char in text)

    def _redact_sensitive_numbers(self, text: str) -> str:
        text = re.sub(r"\b(?:\d[ -]*?){13,19}\b", "[CARD_NUMBER]", text)
        text = re.sub(r"\b\d{17}[\dXx]\b", "[ID_NUMBER]", text)
        return text
