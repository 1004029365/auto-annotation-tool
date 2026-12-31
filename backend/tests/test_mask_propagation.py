import cv2
import numpy as np
import pytest

from app.config.algorithm import FeatureMaskConfig
from app.core.preprocessing.mask_propagation import MaskPropagationError, propagate_mask
from app.core.preprocessing.masks import build_feature_mask


def test_identity_and_clipped_integer_translation():
    source = np.zeros((13, 19), np.uint8)
    source[3:11, 5:14] = 255
    sizes = dict(
        template_original_size=(19, 13), target_original_size=(19, 13), target_working_size=(19, 13)
    )
    np.testing.assert_array_equal(propagate_mask(source, -5e-10 * np.eye(3), **sizes), source)

    translation = np.float64([[1, 0, 9], [0, 1, -5], [0, 0, 1]])
    expected = np.zeros_like(source)
    expected[:6, 14:] = 255
    np.testing.assert_array_equal(propagate_mask(source, translation, **sizes), expected)
    assert np.count_nonzero(source) == 72


def _reference_projection(mask, matrix, template_size, target_size, target_working):
    # 从每个目标工作像素中心逆查原图对应位置；不调用 OpenCV 变换或被测坐标函数。
    row, col = np.indices(target_working[::-1])
    target_x = (col + 0.5) * target_size[0] / target_working[0] - 0.5
    target_y = (row + 0.5) * target_size[1] / target_working[1] - 0.5
    template = np.linalg.solve(
        matrix, np.stack([target_x.ravel(), target_y.ravel(), np.ones(col.size)])
    )
    x = (template[0] / template[2] + 0.5) * mask.shape[1] / template_size[0] - 0.5
    y = (template[1] / template[2] + 0.5) * mask.shape[0] / template_size[1] - 0.5
    x, y = np.rint(x).astype(int), np.rint(y).astype(int)
    valid = (0 <= x) & (x < mask.shape[1]) & (0 <= y) & (y < mask.shape[0])
    expected = np.zeros(col.size, np.uint8)
    expected[valid] = mask[y[valid], x[valid]]
    return expected.reshape(row.shape)


@pytest.mark.parametrize("scenario", ["identity", "rotation", "scale", "perspective"])
def test_mixed_mask_projection_with_different_rounded_working_sizes(scenario):
    template_size, target_size = (179, 113), (167, 131)
    # 长边 73，按各自长宽比取整。
    template_working, target_working = (73, 46), (73, 57)
    mask = build_feature_mask(
        FeatureMaskConfig.model_validate(
            {
                "include": [{"x0": 0.07, "y0": 0.10, "x1": 0.99, "y1": 0.91}],
                "exclude": [
                    {
                        "type": "rotated_rect",
                        "cx": 0.5,
                        "cy": 0.45,
                        "width": 0.54,
                        "height": 0.20,
                        "angle": 29.0,
                    },
                ],
            }
        ),
        template_working,
    )
    assert mask is not None and mask[20, 36] == 0 and mask[7, 10] == 255
    matrix = np.eye(3)
    if scenario in {"rotation", "scale"}:
        angle, scale = (31.0, 1.0) if scenario == "rotation" else (0.0, 0.73)
        matrix[:2] = cv2.getRotationMatrix2D((72.23, 50.71), angle, scale)
    elif scenario == "perspective":
        matrix = np.float64([[0.92, -0.08, 7.4], [0.13, 0.91, 2.1], [0.0007, -0.0011, 1]])

    actual = propagate_mask(
        mask,
        matrix,
        template_original_size=template_size,
        target_original_size=target_size,
        target_working_size=target_working,
    )
    expected = _reference_projection(mask, matrix, template_size, target_size, target_working)
    assert expected.dtype == actual.dtype == np.uint8
    assert set(np.unique(actual)) == {0, 255}
    np.testing.assert_array_equal(actual, expected)


@pytest.mark.parametrize(
    "matrix",
    [np.eye(2), np.zeros((3, 3)), np.eye(3) * np.nan, [[1, 0, 0], [0, 1, 0], [1, 0, -8]]],
    ids=["wrong-shape", "singular", "nonfinite", "horizon"],
)
def test_invalid_homography_is_rejected(matrix):
    with pytest.raises(MaskPropagationError):
        propagate_mask(
            np.full((13, 19), 255, np.uint8),
            matrix,
            template_original_size=(19, 13),
            target_original_size=(19, 13),
            target_working_size=(19, 13),
        )
