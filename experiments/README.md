# FabObscura 第 8 节的独立模拟实验

[研究稿](../docs/paper.md) · [汇总 CSV](../output/quality/summary.csv) · [条件对照图](../docs/quality.svg) · [逐帧记录目录](../output/quality)

这套评估单独运行，工作室不加载神经网络。没有收集人类评分。实验目标是让同一批图像在不同参数下可比较，原论文数据与作者的光线追踪程序未随本项目提供。

## 复核现有结果

在项目根目录执行 `.venv/bin/python experiments/summarize.py`。只需 Python 标准库。它核对样本数、帧序、条件组合、取值范围、层尺寸和两种特征损失，再输出汇总表和曲线。单个 CSV 含 157 行数据，旁边的 JSON 保存输入序列像素摘要、图标名和输入边长。

## 从头计算

本次使用 macOS、Python 3.14、PyTorch MPS。建议使用独立环境。参考版本见 [requirements.txt](requirements.txt)。权重和字体不打包进工程。以下下载文件的摘要由程序核对。

~~~sh
mkdir -p /tmp/pmk-assets
curl -fL https://storage.googleapis.com/tensorflow/keras-applications/vgg19/vgg19_weights_tf_dim_ordering_tf_kernels_notop.h5 -o /tmp/pmk-assets/pmk-vgg19.h5
curl -fL https://cdn.jsdelivr.net/npm/@fortawesome/fontawesome-free@6.7.2/webfonts/fa-solid-900.ttf -o /tmp/pmk-assets/pmk-fa.ttf
curl -fL https://raw.githubusercontent.com/FortAwesome/Font-Awesome/6.7.2/metadata/icons.json -o /tmp/pmk-assets/pmk-icons.json
uv run --no-project --with-requirements experiments/requirements.txt python experiments/test_quality.py
uv run --no-project --with-requirements experiments/requirements.txt python experiments/quality.py --assets /tmp/pmk-assets
uv run --no-project --with-requirements experiments/requirements.txt python experiments/perspective.py
python3 experiments/summarize.py
~~~

默认重算并覆盖同名测量结果。`--resume` 跳过已存在且输入摘要和分辨率匹配的完整组，模型或采样代码发生变化时请从头运行。支持 `--device cpu`。GPU 与 CPU、不同并行批次的浮点结果可能略有差异。第一轮运行中对单轴条纹沿自由轴的透视缩放作了修正，已替换最先完成六组中的相关行。后续按目标逐帧复用特征，减少峰值内存。所有最终结果使用完整 600 像素输入。

## 自变量与输出

- [quality.py](quality.py) 在两张平行平面之间求交。观察平面采样格为 600 × 600，前膜遮挡置黑，透光时按校正或未校正的连续条带决定帧号，在后图上读取最近像素。超出边界记黑，不做补光或去条纹。每个轴的眼位以对应帧序为步长移动。距离和间隔用英寸，透明单元宽度用像素，2 英寸画幅按 300 像素/英寸解释。
- 每组取 4 帧，在 1–10 px 分别比较 4×1 直条和 2×2 格栅，共 80 次。3 px 再加 3×3 的 9 帧。对 2×2、3 px 的 4 帧，扫描 10、20、40 英寸与 0.125、0.25、0.5 英寸的组合，开关校正，复用前面的基准四帧，新增 68 次。合计每组 157 次。
- [perspective.py](perspective.py) 单独使用山手线、鲸鱼、北海道和两国站各自首帧，中心方裁，按原文图 24、25 的距离组合输出[32 条诊断记录](../output/quality/perspective.csv)。wrong_source_fraction 的分母只含透光且落在纸内的射线。它不代表人眼可见重影的比例。
- [summarize.py](summarize.py) 以帧为观察单位，按条件分别汇总全部、动画和图标数据。列依次给出均值、中位数、总体标准差、最小和最大值。不同帧同属一组，未将其视为独立被试作显著性检验。
- 逐帧的 l0、l5、l10、l19、l28 是各层激活前卷积输出的均方差。vgg 为五个均方差之和。vgg_sum 按每层元素数加权还原论文所列平方范数之和。五层边长为 600、300、150、75、37，通道数依次为 64、128、256、512、512。灰度复制为三通道，按 [Keras VGG19](https://keras.io/api/applications/vgg/) 的 BGR 均值预处理，在 PyTorch 中使用相同卷积核和池化顺序。
- 原论文见 [Sethapakdi 等，UIST 2025，第 8 节](https://vis.csail.mit.edu/pubs/fabobscura.pdf)。图标为 [Font Awesome Free 6.7.2](https://github.com/FortAwesome/Font-Awesome/tree/6.7.2)，参见[授权说明](https://github.com/FortAwesome/Font-Awesome/blob/6.7.2/LICENSE.txt)。本项目只保存名称和计算结果。15 组几何动画由本项目程序生成。图标候选池为固定种子抽取的 1000 个实心图标，取 15 个交错子序列各前 9 个，实际使用 135 个。
