# 标注数据与坐标

## 第 2 阶段真实样本观察

只读检查了一份真实模板 JSON。顶层有 `version`、`flags`、`shapes`、`imagePath`、`imageData`、`imageWidth`、`imageHeight` 和 `description`。声明 1920×1080，与解码出的 JPEG 一致；`imageData` 为 null。18 条形状均为 `shape_type: rectangle`，每条 `points` 含四个浮点 [x,y] 点。本样本的值明显超出 [0,1] 且落在图片尺寸内，符合原图像素坐标。不能据一份样本定稿顶点顺序、其他类型、必填字段或序列化规则。形状还包含 `kie_linking`、`label`、`score`、`group_id`、`description`、`difficult`、`flags`、`attributes` 等字段；后续适配不得擅自丢弃。尚未实现解析、导出或坐标迁移。

## 内部模型

`ImageAnnotations` 保存文件名、原始宽高与标注集合。`Annotation` 保存 ID、类别、来源、质量状态、可选置信度、可选原始矩形以及保留顶点顺序的多边形。`PixelRectangle` 使用内部的左上角与像素宽高；与外部形状定义无关。

内部位置均为原始图像像素：左上角为原点，x 向右、y 向下，可为浮点。模板、目标、预处理工作图及 Konva 画布坐标不能混用。透视四边形不提前转为轴对齐矩形。

`AnnotationJsonParser` 与 `AnnotationJsonGenerator` 以 `AnnotationDocument` 交换数据，后者可保留原始 JSON 文本。确认导出协议后，补充合法性检查、边界和数值精度约定、未知字段保留及 JSON 往返测试。
