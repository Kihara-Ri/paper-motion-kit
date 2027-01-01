# 纸上动画

![八张卡在动](docs/cards.gif)

把几张画切成细条印在一张纸上，盖上一张黑条纹的膜，轻轻一推，画就动起来。这个工具负责中间的部分：选图、预览、检查哪里会糊，然后给出能直接打印的 PDF。

**[直接打开网页版](https://kihara-ri.github.io/paper-motion-kit/)**，不用安装。

*Paper Motion Kit turns a few drawings into a printable barrier-grid (scanimation) card: preview it in a local web studio, check legibility, and download a true-to-size PDF. The interface and docs are in Chinese.*

![工作室：上半张盖着膜](docs/studio-half.png)

## 开始

[网页版](https://kihara-ri.github.io/paper-motion-kit/)能选卡、导入图片、检查和下载打印稿。计算都在你的浏览器里完成，图片不会上传。第一次打开要载入约 15 MB 的制版程序，动画会先出现。

要接上 AI，或使用命令行，就装在自己的电脑上。

需要 Python 3.11 或更新版本。

~~~bash
git clone https://github.com/Kihara-Ri/paper-motion-kit.git
cd paper-motion-kit
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e .
python -m papermotion studio
~~~

打开 <http://127.0.0.1:4175/>。程序只在本机运行，图片不会上传。目前只在 macOS 上测试过。

## 能做什么

- **28 张现成的卡**，也可以导入自己的 2 到 8 张图。
- **两种膜。** 用现成的光栅膜，或自己印一张：平移、旋转、视差、双层，以及它们的组合。
- **先看再印。** 拖动膜看效果，标出盖上膜后容易糊的地方，并试算更清楚的参数。
- **按真实尺寸打印。** 输出 A4 或 2L 相纸的 PDF，附 100 mm 标尺和膜的校准页；现成膜模式还支持 [54 种国际纸张和相纸尺寸](docs/paper-sizes.md) 的 JPEG 与专用校准片。
- **接上 AI。** 对 Claude 说“做一张小猫眨眼的卡”，它会画好、配好参数，直接放到网页上。见[接入方法](docs/ai.md)。

## 打印

默认参数对应作者手里的一张膜：145 × 105 mm，三张画，条纹周期 1.768 mm。你的膜很可能不同。先看一眼包装或量一下周期，再用[校准页](output/studio/grid-145/grid-check.pdf)核对；对不上时选“自己印膜”，把膜和画一起印出来。

打印时选“实际大小”或 100%，不要“适合页面”。先量标尺，再裁。

罗森明信片 JPEG 打印有固定边距，不能直接按 100% 假设。网页版选择明信片 → 冲印设置与校准 → 应用罗森实印预设，下载时已反向补偿条纹周期。换机器要重新量尺。见[固定边距打印指南](docs/hagaki-lawson.md)。

周期 1.768 mm 来自实际试印。透明缝宽 0.370 mm 是照片估计值，现在这 28 张卡和自己印膜的模式都只做过电脑模拟，还没有逐张印出来验证。

## 文档

| | |
|---|---|
| [使用指南](docs/studio.md) | 每种膜怎么印、怎么装 |
| [让 AI 把方案放到网页上](docs/ai.md) | 登记、用法、接口 |
| [画质检查](docs/advisor.md) | 怎样判断一张画会不会糊 |
| [研究文章](docs/paper.md) | 手里有一张光栅膜，怎样为它设计动画 |
| [与 FabObscura 的对照](docs/fabobscura.md) | 相关研究、参考来源和差别 |
| [抽拉卡与机械封套](docs/pull-cards.md) | 更早的几款：生日卡、快门相机 |
| [工程方案](ARCHITECTURE.md) · [验证记录](VALIDATION.md) | 结构、数据格式、验收方法 |

## 目录

| | |
|---|---|
| `papermotion/` | 程序和网页 |
| `idea-cards/` | 28 张卡的画法和打印稿 |
| `examples/` `profiles/` | 命令行工程和膜、封套的规格 |
| `output/` | 试印稿、样张和实验数据 |
| `experiments/` | 清晰度实验 |
| `site/` | 把工作室做成网页版 |
| `a6-*` `lenticular-proof/` `slit-sleeve-orchard/` | 早期试验的脚本 |

## 测试

~~~bash
python -m pip install -e '.[test]'
python -m unittest discover -s tests
~~~

网页版用 `python site/build.py build/site` 生成，推送到 `main` 后由 GitHub Actions 发布，测试是 `tests/site.cjs`。

网页测试另需 Node、Playwright 和 Chrome，运行方法写在 `tests/*.cjs` 开头。

## 许可

程序、文档和画稿使用 [MIT 许可](LICENSE)。内嵌的 [Noto Sans SC](papermotion/fonts/OFL.txt) 子集和 [Instrument Sans](papermotion/web/InstrumentSans-OFL.txt) 仍按 SIL Open Font License 授权。
