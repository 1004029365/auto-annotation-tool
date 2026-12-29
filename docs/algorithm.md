# 匹配、迁移及诊断

第 2 阶段已实现图片读取、预处理、SIFT、FLANN KNN、Lowe Ratio Test、CLI 和独立调试绘图。保留 `FeatureMatcher`、`FeatureSet`、`FeatureMatch`、`MatchResult` 的原有公共方法与返回契约。FastAPI 无业务匹配接口；RANSAC、单应矩阵估计、标注迁移和质量判断仍未实现。

## 实现

1. `read_image` 用 pathlib 读取文件字节、OpenCV 按内容解码为 BGR uint8，可处理中文和空格路径。支持当前 OpenCV 构建可识别的常见格式（如 JPEG、PNG、BMP、TIFF、WebP）；以文件存储的像素坐标为准，不自动应用 EXIF 旋转。缺失、无法读、空文件、损坏与不支持的内容给出具体信息。
2. `prepare_image` 可转灰度，将长边等比缩到 `max_image_size`，不放大小图。整数尺寸取整后按轴恢复：原图像素中心位置为 `(工作坐标 + 0.5) × 原尺寸 / 工作尺寸 − 0.5`。CLAHE 在缩小后的灰度图或 BGR 图的 Lab 明度通道运行，默认关闭；比较数据见[测试报告](test-report.md)。
3. SIFT 在高斯尺度空间中定位局部极值，确定主方向并生成 128 维方向梯度描述子。使用 OpenCV `detectAndCompute`；坐标转换时不改变列表顺序，特征点索引与描述子行一一对应。无特征返回空集合与 `None` 描述子。
4. FLANN 用 KD-tree 加速近邻搜索，所用树数与检查次数来自 YAML。模板描述子是 query，目标描述子是 train。初始数量为至少找到一个候选的模板查询数；Lowe Ratio Test 仅处理两个候选的查询，接受 `best_distance < ratio_threshold × second_distance`，跳过缺少次近邻及无法区分的等距候选。
5. 本阶段实验采用 ratio `0.65`、最少 `20` 个通过点。结果数量达标只表示找到候选对应；重复纹理、共享局部图案仍会产生误配。置信度字段未计算，保持 `None`。因数量不足而失败时保留已筛选的候选供诊断，失败结果不得用于后续标注。

## 可观测性与 CLI

`inspect_sift_pair` 依次执行读取、预处理、特征提取（均区分模板和目标）、FLANN、Ratio Test。阶段记录实测耗时、状态、规模、失败代码和原因。图像阶段按像素计规模，特征提取输出以特征点计，后两阶段按模板查询或匹配条数计。缺失素材或损坏时使用 `TEMPLATE_IMAGE_UNREADABLE` / `TARGET_IMAGE_UNREADABLE`；无特征使用相应 `*_FEATURES_EMPTY`；无效描述子、FLANN 异常及筛选不足有独立代码。阶段失败即停止；未测字段为 `None`，已测零值为 0。

`python -m app.cli match --template <path> --target <path>` 输出结构化 JSON；`status: matched` 仅表示候选数达标。退出码 0 为达标，2 为输入或算法验证失败（详见 JSON 和 argparse 参数错误提示），1 为配置或调试写入错误。使用 `--config` 覆盖 YAML；`--debug` / `--no-debug` 覆盖 `algorithm.debug.save_match_image`。每次调试写入新的本地 `data/debug/sift-*/`，输出双方特征点图、初始连线、筛选后连线；每张连线图最多均匀抽取 100 对，实际计数不受影响。只为执行过的阶段生成图。普通日志与结构化诊断分开；不写标注产物或覆盖原图。

## 下一阶段

在独立 geometry 模块用 RANSAC 从非退化点对估计模板→目标单应矩阵。用目标原图像素计算重投影误差，检查内点数/比例、空间覆盖、点对重复与退化，并用已知变换和独立拍摄的柜体目标图验证。未通过时拒绝标注迁移。后续保留透视四边形，检查边界、面积和形状；按需扩展调试输出和诊断展示。`SuperPointLightGlueMatcher` 仍仅保留架构设想。
