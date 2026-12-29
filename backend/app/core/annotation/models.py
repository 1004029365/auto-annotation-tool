"""内部标注模型，仅用于应用内存；不定义外部 JSON 字段。"""

from dataclasses import dataclass
from enum import StrEnum

from app.core.geometry.types import PixelPoint


class AnnotationSource(StrEnum):
    MANUAL = "manual"
    TRANSFERRED = "transferred"


class QualityStatus(StrEnum):
    UNCHECKED = "unchecked"
    ACCEPTED = "accepted"
    REVIEW_REQUIRED = "review_required"
    REJECTED = "rejected"


@dataclass(frozen=True, slots=True, kw_only=True)
class PixelRectangle:
    """内部轴对齐矩形，以原图左上角和像素宽高表示。"""

    top_left: PixelPoint
    width: float
    height: float


@dataclass(frozen=True, slots=True, kw_only=True)
class Annotation:
    annotation_id: str
    category: str
    source: AnnotationSource
    original_rectangle: PixelRectangle | None = None
    polygon: tuple[PixelPoint, ...] = ()
    quality: QualityStatus = QualityStatus.UNCHECKED
    confidence: float | None = None


@dataclass(frozen=True, slots=True, kw_only=True)
class ImageAnnotations:
    image_filename: str
    image_width: int
    image_height: int
    annotations: tuple[Annotation, ...]
