"""标注顶点迁移入口，与具体图像特征匹配器无关。"""

from app.core.geometry.types import Homography, PixelPoint


def transform_polygon(
    template_polygon: tuple[PixelPoint, ...], matrix: Homography
) -> tuple[PixelPoint, ...]:
    """用模板到目标的矩阵投影原图像素顶点，按原顺序返回目标像素顶点。

    透视四边形不转为轴对齐矩形。此方法目前抛出 NotImplementedError。
    """
    raise NotImplementedError("Annotation polygon transformation is not implemented")
