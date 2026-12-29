"""独立几何类型，位置以原始图片像素表示。"""

from typing import TypeAlias

PixelPoint: TypeAlias = tuple[float, float]
MatrixRow: TypeAlias = tuple[float, float, float]
Homography: TypeAlias = tuple[MatrixRow, MatrixRow, MatrixRow]
