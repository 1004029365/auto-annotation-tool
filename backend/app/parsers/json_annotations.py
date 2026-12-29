"""JSON 适配契约：真实样本确认后再实现。"""

from abc import ABC, abstractmethod
from dataclasses import dataclass

from app.core.annotation.models import ImageAnnotations


@dataclass(frozen=True, slots=True)
class AnnotationDocument:
    """保留整个解析前文本，供导出适配器保留未知字段。"""

    annotations: ImageAnnotations
    original_json: str | None = None


class AnnotationJsonParser(ABC):
    @abstractmethod
    def parse(self, source_json: str) -> AnnotationDocument:
        """将经确认的 JSON 结构解析成内部原图像素坐标，并保存原文。"""


class AnnotationJsonGenerator(ABC):
    @abstractmethod
    def generate(self, document: AnnotationDocument) -> str:
        """按确认的格式导出，保留未知字段；无法转换时抛出明确异常。"""
