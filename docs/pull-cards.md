# 抽拉卡与机械封套

这里是网页工作室之前的几款作品：装进封套、用手抽拉的卡片。程序和测试仍然保留，用命令行构建。安装方法见[项目首页](../README.md)。

预览和打印稿不随仓库提供。先运行对应的命令，再打开生成的文件。

默认预览提供三张光栅动画内卡。把一张 179 × 97 mm 的单面印图放进现成红色封套，用手向右抽，竖缝就会依次露出构成动作的条纹。整张纸可以抽出 180 mm。[打开印样室](http://127.0.0.1:4173/print-studio/) · 三页 A4 打印稿（构建后在 `output/pdf/scanimation-cards.pdf`）

## 快速运行

Python 3.11 或更新版本，在本目录执行：

~~~bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e .
python -m papermotion preview
~~~

Windows 使用对应的虚拟环境激活命令即可。已测试依赖版本见 requirements-tested.txt；该文件是本次验证环境记录，不表示打印机需要使用某种特殊软件。

拖动画面或滑杆，在任意位置松手或推回。「栅窗放大」便于盯住轮辐、鱼嘴或镜头。两种取景都保留 180 mm 行程。两侧微移按钮每次移动四分之一栅距。内卡在零位时右端比套口深 1 mm。

| 印图 | 慢慢抽出时可以观察什么 |
| --- | --- |
| 小鱼吞珠 | 鱼嘴一张一合，成串的蓝珠向左进入嘴里。鱼头移出竖栅以后，鱼尾还会在剩下的缝里摆动。[看鱼嘴](http://127.0.0.1:4173/print-studio/?card=fish&view=detail) |
| 向前骑行 | 整车向右走，两个三辐车轮向同一个方向转动。适合体验长距离抽拉，反推时轮子也倒转。[看车轮](http://127.0.0.1:4173/print-studio/?card=bicycle&view=detail) |
| 快门露花 | 相机中央的大镜头在约 2.02 mm 时露花，约 4.04 mm 时再次闭合。镜头随内卡移出栅窗，露出纸上的交织纹。[看镜头](http://127.0.0.1:4173/print-studio/?card=shutter&view=detail) |

只有印图与透光缝重叠的地方会出现光栅动效。栅距约 4.04 mm，缝宽约 2.02 mm，两者均按商品截图估算。先按 A4 实际大小或 100% 单面打印一款，核对 50 mm 标尺，再沿裁标裁下。离线印样室（构建后在 `build/camera-shutter/print-studio/index.html`） · 三张原图 ZIP（构建后在 `build/camera-shutter/print-studio/print-pack.zip`）

小鱼款参照了 Michael Bach 示例中圆点向嘴里移动的效果。示例移动上面的格栅，实体卡移动下面的印纸，两种操作都改变印纹与透光缝的相对位置。[Michael Bach 的 Kinegram](https://michaelbach.de/ot/mot-scanimation/)

### 七款连续揭画

上一组印图沿套口依次展开，可用 `python -m papermotion build examples/camera-shutter/full-draw-collection.json --out build/panoramas` 单独重建。七页 A4 打印稿（构建后在 `output/pdf/stock-card-collection.pdf`）

| 页码 | 内卡 | 抽出时看到的变化 |
| --- | --- | --- |
| 1 | 镜头露花 | 看套口处的两道金边，开口由一条细线逐渐变宽。紫色花头印在大镜头内，插入时藏在上方实边后面。约 151 mm 时花瓣开始露出，约 166 mm 时紫花露全，约 179 mm 时整块镜片移出。 |
| 2、3 | 眨一次眼、双翼展开 | 眼睑在行程中点合拢一次再睁开。蝴蝶从一侧翅尖，经蝶身，一直展开到另一侧翅尖。 |
| 4、5 | 一次心跳、一道反光 | 一次抽拉描出一段完整心跳曲线。反光款的同一道亮带在套口从上沿走向下沿。 |
| 6、7 | 潮水上涨、花枝长出 | 水线随抽拉一直升高。花枝款沿同一根茎逐步露出叶片与花头。 |

每张都可单独下载 PDF 或带打印分辨率的 PNG。七款揭画预览（构建后在 `build/camera-shutter/panoramas/index.html`） · 七张原图 ZIP（构建后在 `build/camera-shutter/panoramas/print-pack.zip`）

## 制作长行程相机样卡

传动机构样机保存在独立入口。拖动拉耳可查看 0、60、120、180 mm 依次对准的四档镜头。[传动样机预览](http://127.0.0.1:4173/long-pull/)

抽出的卡为单层，卡身 179 × 97 mm，右端连着拉耳。封套内另设一片镜头印片和一个直角拨杆。长臂销在抽卡的斜槽里行走，短臂销把印片推过 3.03 mm。封面只在大镜头圆内开 10 条透光缝，栅距 4.04 mm，缝宽 1.01 mm。全开时约四分之一的镜孔透光，花面仍带固定竖栅。

在 180 mm 处，印片的末端凹口对准定位弹片，抽卡左端的开口槽退出长销。最后 8 mm 让卡片完全离开凸出的套口。套口和销钉座使封套最宽处达到 190 mm、总高 106 mm。此款需要制作新的封套。

运行 `python -m papermotion build examples/camera-shutter/lever-sleeve.json --out build/camera-shutter`。打样稿共 6 页，第 1 页是相机和抽卡，第 2–4 页是底板及导向层，第 5 页是带印纹的滑片、拨杆和定位弹片，第 6 页有装配顺序和透栅校样。A4 单面按 100% 打印，核对 50 mm 标尺后再裁。叠厚、手感、末端保持和回插要通过实体样卡确认。原尺寸打样稿（构建后在 `build/camera-shutter/long-pull/print-kit.pdf`） · 印张与 11 件刀线（构建后在 `build/camera-shutter/long-pull/print-pack.zip`）

## 制作直接抽动印片的四帧样卡

封面保留按截图估算的 4.04 mm 栅距。新刀线中每条透光缝宽 1.01 mm，两缝之间保留 3.03 mm 红色纸肋。四幅画各取四分之一的竖条，交织在同一张 179 × 97 mm 的内卡上。每向右移动一条缝宽，下一幅画便与所有透光缝对齐。在竖栅内再拉到 4.04 mm，会重新对准闭合帧。镜头离开封套后可直接看见纸面的交织印纹。

运行 `python -m papermotion build examples/camera-shutter/project.json --out build/camera-shutter/single-layer`。按 A4 实际大小单面试印。第 1 页裁窄缝封面，第 2 页折导向纸套，第 3 页裁内卡，第 4 页供核对各拉距透过栅缝看到的镜头。50 mm 标尺、裁缝宽度及零位需要在纸样上核对。[短行程预览](http://127.0.0.1:4173/single-layer/preview.html) · 原尺寸打印稿（构建后在 `build/camera-shutter/single-layer/print-kit.pdf`）

### 传统两帧对照

上一个宽缝版本使用 2.02 mm 透光缝与两张照片作中心露花印纹，工程保存在 [宽缝内卡](../examples/camera-shutter/wide-slit-radial.json)。

外层沿用现成封套。以商品图标注的外宽 180 mm 作比例尺，上、下两条取样带都能辨认出 38 条缝。估算平均栅距为 4.04 mm，透光缝约 2.0 mm。按半个栅距编排两帧，内卡从零位向右移动约 2.02 mm 到达打开帧，4.04 mm 再次闭合，机身随内卡一起向右移动。[固定封套规格](../profiles/existing-red-sleeve.json)

运行 `python -m papermotion build examples/camera-shutter/two-frame.json --out build/camera-shutter/two-frame` 可重建两帧版本。印张上半页是原尺寸内卡，下半页是零位与打开位置的目视对照。两帧预览（构建后在 `build/camera-shutter/two-frame/preview.html`） · 两帧打印稿（构建后在 `build/camera-shutter/two-frame/print-kit.pdf`）

选择实际大小或 100% 单面打印，量页底的 50 mm 标尺，再沿裁标裁成 179 × 97 mm。交织图朝向栅缝，从右侧将内卡推到底，再缓慢拉出。条距、缝宽和零位来自截图估算，量产前应以首件核对两端能否同时显出同一帧。

## 套口胶片长行程样卡

这张 179 × 97 mm 的内卡在上沿印了一排 18 × 12 mm 的镜头特写。推到底时，红色封套上方的实边盖住整排图。向右抽出 26、46、66、86 mm 时，套口依次完整露出闭合、微开、半开、全开四幅图。已经抽出的画面会并排留在套外，中央的大相机随内卡移动，镜头保持闭合。

运行 `python -m papermotion build examples/camera-filmstrip/project.json --out build/camera-shutter/filmstrip`。在预览中拖动内卡，或点「看下一幅」放大套口。打样时按 A4 实际大小单面打印，沿四角裁标裁下内卡，装入同一只红色封套。套口胶片预览（构建后在 `build/camera-shutter/filmstrip/preview.html`） · 胶片打印稿（构建后在 `build/camera-shutter/filmstrip/print-kit.pdf`）

## 预览生日抽拉卡

运行 `python -m papermotion preview examples/birthday-pull-card/project.json --port 4174`，打开[生日卡预览](http://127.0.0.1:4174/)。构建后也能直接打开生日卡离线版（构建后在 `build/birthday-pull-card/preview.html`）或生日卡打印稿（构建后在 `build/birthday-pull-card/print-kit.pdf`）。生日样卡使用参考图标注的外壳 180 × 100 mm 和内页 179 × 97 mm。

捏住红色栅格纸套右边的缺口向右拖。经过 2 mm 时祝福换字，继续拖会露出交织图，直到整张内页离开纸套。取出后点「翻看背面」可以看到实际的背面图稿，点「推回纸套」会将内页正面朝上放回。手机可以用手指操作，也可以用「抽出内页」看一次演示。

「换帧近看」放大纸窗，并把滑杆范围收窄到设计的 0–12 mm。滑杆聚焦时，左右方向键按一个帧距移动。整卡视图允许继续抽到 184 mm，此时内页与套口之间留有 4 mm 空隙。

## 制作第一张生日卡

| A4 页 | 材料与打印 | 加工 |
| --- | --- | --- |
| 1 · 光栅封面 | 350 g/m² 白色艺术卡，单面彩印。使用预染红卡时可直接用封面 SVG 切割 | 按实际大小打印，量横竖两根 50 mm 标尺。先挖 38 条白色窄缝，再裁外形及右侧指槽 |
| 2 · 导向纸套 | 可压折薄卡，首样可用 160–200 g/m²，单面 | 挖掉大窗口。沿成对蓝虚线压折，背板折到窗口后方，上、左两片绕到背板外侧的绿色粘口。右侧留作抽口 |
| 3、4 · 双面内页 | 250 g/m² 双面可印纸，参考图为珠光纸。仅这两页一起按 A4 纵向、长边翻转双面打印 | 对光核对十字，用正面裁标裁一张 179 × 97 mm 的长方形。保留全部留白 |

装配时先临时固定纸套，交织图朝窗口，从右边把内页推到左侧折边。封面与纸套左边缘齐平，两个右侧指槽中心对齐。试拉确认整幅字在同一位置切换，再将封面的实心边框贴到纸套窗口四周。胶干后试拉往返，检查纸条有无翘起，内页能否平顺取出。内页正面靠右的小箭头供捏取，上缘短线到达套口时已拉出 12 mm。

本套件设计的透光缝宽 2 mm，纸肋宽 2 mm，周期 4 mm，封面上纸肋的两端始终连着外框。导向纸套的名义通道高度为 97.6 mm，双压线间距为 0.8 mm。条距、折厚和间隙是这套配对纸样的设计值。首件需用最终纸张、打印路径和胶材验证，再决定能否批量生产或与现成商品卡套通用。

切绘软件按毫米原尺寸导入 SVG。只切 `CUT` 组，`SCORE` 组压痕，`GLUE` 组用于查看上胶位置。印刷和刀线分文件，二者的卡片方向和顶边一致。

## 换成自己的正反面

复制 [生日示例工程](../examples/birthday-pull-card/project.json) 所在的目录。把 `animation.files` 改为两张共用画布的图片，第一张对应闭合位置，第二张对应右拉 2 mm。把 `back` 指向可书写的背面设计，省略该字段可留白。该规格的插卡画布为 2148 × 1164 px，图像原点在内页左上。背面图片会等比放入整张插卡，打印时文字保持正读。修改内容后用同一条 build 命令重新生成整套文件。

若要更改帧数、缝宽或有效行程，在 [物理规格](../profiles/pull-card-180x100.json) 中修改相应值，再同时重建封面与插卡。程序会检查行程内的窗口覆盖、纸套净空、捏取位置与 A4 展开尺寸。

## 导入自己或 AI 生成的单张图片

在工程目录放一张图片，例如 my-project/flower.png，再创建 my-project/project.json：

~~~json
{
  "schema_version": 1,
  "name": "my-flower",
  "profile": "../profiles/demo-140x100.json",
  "animation": {
    "type": "iris",
    "blades": 9,
    "asset": "flower.png"
  }
}
~~~

运行：

~~~bash
python -m papermotion build my-project/project.json --out build/my-flower
~~~

素材可以是 PNG/JPEG；有透明背景的 PNG 更便于放入光圈。程序先等比放置一次素材，所有帧共用它的位置与大小，再改变光圈开口。它不会自动去背景或调用 AI，也不会把一张照片自动推断为人物动作。九片叶片只是图案形状；动画帧数由卡套 profile 决定，不等于叶片数。

## 导入已经画好的多帧

~~~json
{
  "schema_version": 1,
  "name": "my-animation",
  "profile": "../profiles/demo-140x100.json",
  "placement_mm": [45, 15, 70, 70],
  "animation": {
    "type": "frames",
    "files": ["f0.png", "f1.png", "f2.png", "f3.png"]
  }
}
~~~

每张图必须共用同一画布尺寸、构图和锚点。导入器对所有帧使用同一个等比变换，不会逐帧裁边。placement_mm 是相对于插卡左上角的共同放置框，单位为毫米；省略时使用整张插卡范围。

固定前饰面可以通过工程的 front 字段指向一张图片。v0.1 要求图片尺寸等于编译画布尺寸；用下面命令查询。编译器会把饰面铺到白底，并严格按 profile 的矩形窗口挖透明孔。源图片中的透明轮廓不定义裁切线。

~~~bash
python -m papermotion profile profiles/demo-140x100.json
~~~

## 使用已有卡套的光圈示例

运行 `python -m papermotion build examples/iris-flower/project.json --out build/iris-flower`。此示例采用 140 × 100 mm 演示插卡，在预览中拖动滑杆观察花朵与光圈。其四页打印稿供已有固定遮罩的路线使用。

| 文件 | 用途 |
| --- | --- |
| print-kit.pdf | 四页 A4：插卡、固定遮罩、固定饰面、标尺与条距检查 |
| interlaced.png | 已交织底图；实际打印优先使用 PDF，防止图片应用自动缩放 |
| front.png | 编译后的固定饰面，矩形孔透明 |
| frames/ | 交织前、已经统一画布的逐帧图片 |
| preview.html | 自包含离线样机；滑块控制内纸位移 |
| insert-trim.svg | 插卡外轮廓，毫米坐标 |
| front-cut.svg | 固定饰面外轮廓与矩形窗口参考 |
| barrier.svg | 黑色遮罩印刷图案，非经过验证的激光刀模 |
| manifest.json | 输入哈希、参数、派生采样密度、输出哈希及未验证状态 |

四页 PDF 的白色栅缝在实体上必须是透明区域或切开的缝。把遮罩页印在普通不透明纸上直接盖住底图，不会得到透视动画。已有卡套可以只用其规格匹配的插卡；本例的 profile 是演示参数，不是对某件商品的测量结果。

## 不要随内容裁掉插卡留白

素材可以去背景、裁掉透明边，但物理插卡必须沿 insert-trim.svg / PDF 外部角标裁。导向、定位与运动余量是结构的一部分。若要剪出相机的外形，优先剪固定的装饰面板；可滑动承载纸仍保持卡套要求的轮廓。

## 采样密度与物理尺寸

光圈示例缝宽 0.4 mm、4 帧，周期 1.6 mm。目标采样为 600 dpi 时，每缝取 10 个像素，然后反算实际文件采样密度为 635 dpi，保证实体缝宽仍是 0.4 mm。生日卡每缝取 24 个像素，对应 2 mm 和 304.8 dpi 的文件采样密度。

PDF 按每像素代表的真实毫米数放置位图，再裁掉边界取整余量。绝不能把整张图片缩放到一个近似尺寸，否则条纹会逐渐错相。打印时选择 Actual size / 100%，先量两根 50 mm 标尺，再用实际卡套验证条纹与行程。

## 制作全行程机械样卡

另有一款需要改造套口、增加活动夹层的机械纸样。七页 A4 图纸包括套口导向销的位置、斜槽滑板、相机面板、转环、八片叶片、花卉底板和可自行裁切的试验套。按 100% 单面打印，先量页脚的 50 mm 标尺。机械夹层结构与装配说明（构建后在 `output/pdf/camera-full-stroke-prototype.pdf`）

先用第 2、3 页和第 4 页的 B 板试传动。固定销留在套口背面，整张内卡向右走 180 mm 时，背面的滑板应向下走 18 mm。脱出时弹片扣住开位，回插时套口销从左端喇叭口重新进入。空载顺畅后再装叶片和镜头。现成封套需要有安装固定销的位置和足够的夹层厚度，实际净空、摩擦、销长和末端到位时机需用首件确认。

修改机械款的尺寸后，可以运行 `python -m papermotion.full_stroke_pdf` 重绘这份图纸。重绘默认使用 macOS 的 Arial Unicode，其他系统可用 `--font` 指定可嵌入且覆盖简体中文的 TrueType 字体。

## 旧版抽拉卡的范围

目前支持单矩形窗口、竖向条纹、向右抽动、共享画布、多帧合成、单图光圈模板，以及上述可取出内页的纸套结构。

上方工作室使用独立的光学编译路径。本次首件尚待实际打印和装配。

四帧图共用同一张鸢尾花相机底图。制版时将三种快门开度画入镜头圆内，再与全露花的底图交织。预览和 PDF 都读取编译好的内卡印图。[相机工程](../examples/camera-shutter/project.json)

## 验证

~~~bash
python -m pip install -e '.[test]'
python -m unittest discover -s tests -v
~~~

测试关注相位、移动方向、周期后漂移、共享裁切坐标、素材比例、透明孔契约、PDF 实际尺寸和 SVG 相位，不只检查“有没有生成文件”。实体装配仍需一次实际打印。

完整记录、浏览器动效回归入口和首件验收要求见 [验证记录](../VALIDATION.md)。

中文工单嵌入 Noto Sans SC 的静态字形子集，生日示例图中使用同一字体。字体来源与许可见 [Google Fonts](https://github.com/google/fonts/tree/main/ofl/notosanssc) 和 [SIL Open Font License](../papermotion/fonts/OFL.txt)。

详细架构、数据模型和下一阶段验收见[工程方案](../ARCHITECTURE.md)。
