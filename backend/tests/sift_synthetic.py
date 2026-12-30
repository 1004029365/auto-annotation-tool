"""可复现的非业务图案，以及已知目标像素位置的场景。"""

import cv2
import numpy as np

from app.core.matchers.base import MatchResult
from app.core.preprocessing.images import Image


def make_texture(seed: int = 32) -> Image:
    random = np.random.default_rng(seed)
    image = np.full((460, 640, 3), 34, dtype=np.uint8)
    for index in range(130):
        center_x, center_y = map(int, random.integers((16, 18), (624, 442)))
        radius = int(random.integers(4, 15))
        color = tuple(map(int, random.integers(86, 254, size=3)))
        if index % 2:
            cv2.circle(image, (center_x, center_y), radius, color, 2, cv2.LINE_AA)
        else:
            cv2.rectangle(
                image,
                (center_x - radius, center_y - radius),
                (center_x + radius, center_y + 4),
                color,
                -1,
            )
        if index % 7 == 0:
            cv2.putText(
                image,
                str(index),
                (center_x, center_y),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.42,
                (248, 248, 248),
                1,
                cv2.LINE_AA,
            )
    return image


def make_unrelated_texture() -> Image:
    random = np.random.default_rng(102)
    noise = random.integers(0, 256, size=(460, 640), dtype=np.uint8)
    texture = cv2.GaussianBlur(noise, (9, 9), 1.7)
    return cv2.cvtColor(texture, cv2.COLOR_GRAY2BGR)


def make_repeated_texture() -> Image:
    tile = np.full((50, 50, 3), 32, dtype=np.uint8)
    cv2.circle(tile, (25, 25), 12, (235, 235, 235), 2)
    cv2.line(tile, (20, 19), (31, 31), (235, 235, 235), 2)
    return np.tile(tile, (9, 12, 1))


def make_target(image: Image, scenario: str) -> tuple[Image, np.ndarray]:
    height, width = image.shape[:2]
    matrix = np.eye(3)
    center = (width / 2, height / 2)
    if scenario.startswith("rotation"):
        angle = float(scenario.split("_")[1])
        matrix[:2] = cv2.getRotationMatrix2D(center, angle, 1.0)
    elif scenario.startswith("scale"):
        scale = float(scenario.split("_")[1])
        matrix[:2] = cv2.getRotationMatrix2D(center, 0, scale)
    elif scenario == "perspective":
        source = np.float32([(0, 0), (width - 1, 0), (width - 1, height - 1), (0, height - 1)])
        corners = np.float32(
            [(33, 24), (width - 41, 8), (width - 5, height - 32), (12, height - 8)]
        )
        matrix = cv2.getPerspectiveTransform(source, corners)
    elif scenario == "oblique":
        source = np.float32([(0, 0), (width - 1, 0), (width - 1, height - 1), (0, height - 1)])
        corners = np.float32([(88, 30), (width - 95, 90), (width - 15, height - 27), (5, 380)])
        matrix = cv2.getPerspectiveTransform(source, corners)
    elif scenario == "uneven_light":
        ramp = np.linspace(0.38, 1.12, width)[None, :, None]
        return np.clip(image * ramp + 13, 0, 255).astype(np.uint8), matrix
    elif scenario == "brightness":
        target = np.clip(image.astype(np.float32) * 0.65 + 38, 0, 255).astype(np.uint8)
        return target, matrix
    elif scenario == "blur":
        return cv2.GaussianBlur(image, (7, 7), 1.5), matrix
    elif scenario == "occlusion":
        target = image.copy()
        target[115:340, 150:415] = 10
        return target, matrix
    elif scenario == "same":
        return image.copy(), matrix
    elif scenario != "repeated":
        raise ValueError(f"Unknown synthetic scenario: {scenario}")
    else:
        matrix[:2, 2] = (13, 17)
    return cv2.warpPerspective(image, matrix, (width, height), borderValue=(34, 34, 34)), matrix


def make_watermarked_pair(scenario: str) -> tuple[Image, Image, np.ndarray]:
    """合成柜体纹理随场景变换，画幅上的固定字样不随场景移动。"""
    template = make_texture()
    template[:62] = 34
    template[398:] = 34
    target, matrix = make_target(template, scenario)
    for image in (template, target):
        for y_coord, text_line in (
            (29, "CAMERA 12  |  2030-05-01  08:45:26"),
            (56, "RECORD 45061 / CHANNEL 07"),
            (424, "DEVICE ID 907552 / STATION 105"),
            (452, "SYSTEM MONITOR  #0123456789"),
        ):
            cv2.putText(
                image,
                text_line,
                (15, y_coord),
                cv2.FONT_HERSHEY_DUPLEX,
                0.72,
                (243, 243, 243),
                1,
                cv2.LINE_AA,
            )
    return template, target, matrix


def correspondence_errors(result: MatchResult, matrix: np.ndarray) -> np.ndarray:
    """用仅用于验证的已知矩阵投影模板点，返回目标原图像素误差。"""
    if not result.matches:
        return np.empty(0)
    source = np.float64([result.template_keypoints[item.template_index] for item in result.matches])
    target = np.float64([result.target_keypoints[item.target_index] for item in result.matches])
    expected = cv2.perspectiveTransform(source.reshape(-1, 1, 2), matrix).reshape(-1, 2)
    return np.linalg.norm(expected - target, axis=1)
