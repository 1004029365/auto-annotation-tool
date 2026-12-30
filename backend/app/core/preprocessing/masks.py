"""按图像边界坐标生成 OpenCV SIFT 工作图掩膜。"""

from math import ceil

import numpy as np

from app.config.algorithm import FeatureMaskConfig, MaskRectangle
from app.core.preprocessing.images import Image, ImageSize

import cv2
import numpy as np

from app.config.algorithm import (
    FeatureMaskConfig,
    MaskRectangle,
    MaskRotatedRectangle
)
from app.core.preprocessing.images import Image, ImageSize



def build_feature_mask(config: FeatureMaskConfig | None, working_size: ImageSize) -> Image | None:
    """返回与工作图等宽高的 uint8 单通道掩膜，允许处为 255，其余为 0。

    矩形边界按原图宽高归一化，左上闭、右下开。工作图像素中心
    的归一化位置与恢复到原图后的归一化边界坐标相同，可直接栅格化。
    未配置任何矩形时返回 None，保持 OpenCV 无掩膜路径。
    """
    if config is None or not (config.include or config.exclude):
        return None
    width, height = working_size
    mask = np.full((height, width), 0 if config.include else 255, dtype=np.uint8)
    for region in config.include:
        _fill_region(mask, region, working_size,255)
        # mask[_region_slices(region, working_size)] = 255
    for region in config.exclude:
        _fill_region(mask, region, working_size, 0)
        # mask[_region_slices(region, working_size)] = 0
    return mask


def _region_slices(region: MaskRectangle, working_size: ImageSize) -> tuple[slice, slice]:
    width, height = working_size
    # 像素 i 的中心在边界坐标 i + 0.5；使用同一舍入规则处理半开区间两端。
    return (
        slice(ceil(region.y0 * height - 0.5), ceil(region.y1 * height - 0.5)),
        slice(ceil(region.x0 * width - 0.5), ceil(region.x1 * width - 0.5)),
    )

# 人工添加旋转矩阵顶点计算函数
def _rotated_rect_points(
    region: MaskRotatedRectangle,
    working_size: ImageSize,
) -> np.ndarray:

    width, height = working_size

    cx = region.cx * width - 0.5
    cy = region.cy * height - 0.5

    rect_width = region.width * width
    rect_height = region.height * height

    rect = (
        (cx, cy),
        (rect_width, rect_height),
        region.angle,
    )

    points = cv2.boxPoints(rect)

    return np.rint(points).astype(np.int32)
# 人工添加：新增统一的区域填充函数
def _fill_region(
    mask: Image,
    region: MaskRectangle | MaskRotatedRectangle,
    working_size: ImageSize,
    value: int,
) -> None:

    if isinstance(region, MaskRectangle):
        mask[_region_slices(region, working_size)] = value

    elif isinstance(region, MaskRotatedRectangle):
        points = _rotated_rect_points(region, working_size)

        cv2.fillPoly(mask, [points], color=value)

    else:
        raise TypeError(f"Unsupported mask region: {type(region)}")
