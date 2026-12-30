# 匹配、迁移及诊断

第 2 阶段已实现图片读取、预处理、SIFT、FLANN KNN、Lowe Ratio Test、CLI 和独立调试绘图。保留 `FeatureMatcher`、`FeatureSet`、`FeatureMatch`、`MatchResult` 的原有公共方法与返回契约。第 3 阶段已加入可选的 RANSAC 单应性验证。FastAPI 无业务匹配接口，标注迁移尚未实现。

## 实现

1. `read_image` 用 pathlib 读取文件字节、OpenCV 按内容解码为 BGR uint8，可处理中文和空格路径。支持当前 OpenCV 构建可识别的常见格式（如 JPEG、PNG、BMP、TIFF、WebP）；以文件存储的像素坐标为准，不自动应用 EXIF 旋转。缺失、无法读、空文件、损坏与不支持的内容给出具体信息。
2. `prepare_image` 可转灰度，将长边等比缩到 `max_image_size`，不放大小图。整数尺寸取整后按轴恢复：原图像素中心位置为 `(工作坐标 + 0.5) × 原尺寸 / 工作尺寸 − 0.5`。CLAHE 在缩小后的灰度图或 BGR 图的 Lab 明度通道运行，默认关闭；比较数据见[测试报告](test-report.md)。
3. SIFT 在高斯尺度空间中定位局部极值，确定主方向并生成 128 维方向梯度描述子。使用 OpenCV `detectAndCompute`；坐标转换时不改变列表顺序，特征点索引与描述子行一一对应。无特征返回空集合与 `None` 描述子。
4. FLANN 用 KD-tree 加速近邻搜索，所用树数与检查次数来自 YAML。模板描述子是 query，目标描述子是 train。初始数量为至少找到一个候选的模板查询数；Lowe Ratio Test 仅处理两个候选的查询，接受 `best_distance < ratio_threshold × second_distance`，跳过缺少次近邻及无法区分的等距候选。
5. 本阶段实验采用 ratio `0.65`、最少 `20` 个通过点。结果数量达标只表示找到候选对应；重复纹理、共享局部图案仍会产生误配。置信度字段未计算，保持 `None`。因数量不足而失败时保留已筛选的候选供诊断，失败结果不得用于后续标注。

## SIFT 掩膜

配置文件可选 `algorithm.sift_masks`。模板与目标分别使用自己的原图边界坐标。普通矩形的坐标以各自原图宽高归一化到 [0, 1]，左上闭、右下开（例如原图宽 1,000 时，`x0: 0.1` 表示左边界距原图左边 100 个像素宽）。以下仅演示语法，勿直接当作业务水印位置：

```yaml
algorithm:
  # 其余字段沿用 config/algorithm.yaml
  sift_masks:
    template:
      include:
        - {x0: 0.07, y0: 0.13, x1: 0.93, y1: 0.86}
      exclude:
        - {x0: 0.42, y0: 0.36, x1: 0.57, y1: 0.48}
    target:
      exclude:
        - {x0: 0.0, y0: 0.0, x1: 1.0, y1: 0.10}
```

`include` 取并集，省略或空列表表示从全图开始；随后扣除全部 `exclude`，重叠处以排除为准。两张图可以各自省略或设为 `null`；单侧没有任何矩形时向 OpenCV 传 `None`，走原有提取路径。区域必须有正宽高。过窄区域在缩小后可能没有覆盖任何工作图像素；没有检测到允许的点时，沿用该侧 `*_FEATURES_EMPTY`，提示已使用配置掩膜。

按工作图每轴实际尺寸将归一化边界映射到像素中心，生成同工作图大小的单通道 `uint8` 掩膜（允许为 255，排除为 0），交给 OpenCV `detectAndCompute`。不改图像像素，输出点仍恢复为原图坐标。OpenCV 掩膜筛选的是关键点中心，邻域可能跨过边界；对水印和变化的屏幕边缘可留缓冲。掩膜不是语义检测，也不会随旋钮或柜体的位置自动移动。

调试模式为实际启用掩膜的一侧另存 `template_mask.png` / `target_mask.png`，用半透明红色覆盖排除区。叠图以原图尺寸显示，并从实际使用的工作图掩膜最近邻还原；缩放时边界可能有像素量化。原有特征点与连线图继续输出。建议优先保留分布在柜体各处的稳定边角，按正确点比例、误差与空间覆盖共同选取区域。实测对比见[测试报告](test-report.md)。

### 人工扩展：旋转矩形

`app/config/algorithm.py` 中人工新增了 `MaskRotatedRectangle`，并将 `FeatureMaskConfig.include` 和 `exclude` 的元素扩为普通矩形或旋转矩形。同一列表允许混用两类合法条目。两种配置约定如下：

| 类型 | 字段 |
| --- | --- |
| 普通矩形 | `x0, y0, x1, y1`；边界为 [0, 1]，要求 `x0 < x1`、`y0 < y1`。没有 `angle` 字段。 |
| 旋转矩形 | `type: rotated_rect`，`cx, cy` 为归一化中心 [0, 1]，`width, height` 为归一化尺寸 (0, 1]，`angle` 为浮点数，默认 `0.0`。 |

现有 YAML 的模板掩膜混用合法的旋转矩形和普通矩形，目标仍为 `null`。一个合法的旋转条目是 `{type: rotated_rect, cx: 0.5, cy: 0.5, width: 0.5, height: 0.2, angle: 30.0}`。

人工实现位于 `app/core/preprocessing/masks.py`。旋转矩形在工作图像素空间以自身中心旋转，传给 OpenCV `boxPoints` 的角度单位是度；在 x 向右、y 向下的图像中，正值使横向边向右下方倾斜。顶点取整后用 `fillPoly` 填充，超出图像部分裁掉。普通矩形仍使用原有半开切片，排除区域仍优先。

当前实现先把中心和宽高换算到工作图，再按给定角度旋转。两个轴的缩放比例因工作尺寸取整而不完全相同时，它与在原图中旋转后再逐轴映射的结果会略有差异。`fillPoly` 包含多边形边缘，零角的旋转版本也不保证和普通矩形逐像素一致。实测边界差异见[测试报告](test-report.md)。

## 可观测性与 CLI

`inspect_sift_pair` 依次执行读取、预处理、特征提取（均区分模板和目标）、FLANN、Ratio Test。阶段记录实测耗时、状态、规模、失败代码和原因。图像阶段按像素计规模，特征提取输出以特征点计，后两阶段按模板查询或匹配条数计。缺失素材或损坏时使用 `TEMPLATE_IMAGE_UNREADABLE` / `TARGET_IMAGE_UNREADABLE`；无特征使用相应 `*_FEATURES_EMPTY`；无效描述子、FLANN 异常及筛选不足有独立代码。阶段失败即停止；未测字段为 `None`，已测零值为 0。

`python -m app.cli match --template <path> --target <path>` 输出结构化 JSON；`status: matched` 仅表示候选数达标。退出码 0 为达标，2 为输入或算法验证失败（详见 JSON 和 argparse 参数错误提示），1 为配置或调试写入错误。使用 `--config` 覆盖 YAML；`--debug` / `--no-debug` 覆盖 `algorithm.debug.save_match_image`。每次调试写入新的本地 `data/debug/sift-*/`，输出双方特征点图、初始连线、筛选后连线；每张连线图最多均匀抽取 100 对，实际计数不受影响。只为执行过的阶段生成图。普通日志与结构化诊断分开；不写标注产物或覆盖原图。

## RANSAC 与单应矩阵

添加 `--geometry` 时，仅在 Ratio Test 达标后运行几何验证：

1. 使用模板与目标原图的像素坐标。重复端点按匹配顺序保留首个两端均未使用的点对；其余候选不计为内点。少于四对有效点、近共线或无法估计全秩矩阵时失败。近共线用中心化坐标的最小与最大奇异值之比判断（不大于 0.0001）。
2. 用 OpenCV RANSAC 估计模板→目标单应矩阵。以最终矩阵对 RANSAC 内点复核：模板点经齐次除法投影后，与目标对应点的欧氏距离不得超过 `ransac.reprojection_threshold`（目标原图像素，默认 3）。默认最多迭代 2,000 次，置信参数为 0.995。
3. 内点至少 15 个，占全部 Ratio Test 候选至少 50%（分母包括被降为外点的重复端点）。分别以模板、目标内点凸包面积除以各自原图面积，覆盖率均至少 5%。这些门槛可由 YAML 中的 `quality` 配置。若模板范围内存在齐次分母的零点，则拒绝矩阵。门槛为实验值，需用独立实拍验证。

通过时状态为 `verified`，并在 `diagnostics.homography_matrix` 返回模板→目标矩阵；未通过时状态为 `failed`、退出码 2，矩阵为 null，报告失败阶段和原因。已拟合时，`diagnostics.reprojection_error` 是内点误差中位数；可选 `geometry` 区块包含 P95 及两侧凸包覆盖率。两种误差均为目标原图像素。前置匹配失败或无有效估计时，几何指标为 null。调试图继续显示 SIFT 候选。矩阵通过只表明点对符合当前几何门槛，不能验证柜体型号、排除重复图案造成的一致误配，或保证整幅图在明显视差下适用。

后续需要独立实拍目标验证，并在标注迁移阶段保留透视四边形、检查边界、面积和形状。`SuperPointLightGlueMatcher` 仍仅保留架构设想。
