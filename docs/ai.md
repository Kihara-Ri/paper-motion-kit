# 让 AI 把方案放到网页上

AI 通过本机的 MCP 接口，把一整套方案（膜的参数、每一张画、一段说明）直接送进[工作室](http://127.0.0.1:4175/)。写法和 info-library 相同：Python 标准库，由 AI 客户端启动，不联网，不需要密钥。

## 接上

在 Claude Code 里登记一次，之后每个会话都能用：

~~~sh
claude mcp add --scope user paper-motion -e PYTHONPATH="$HOME/DEV/paper-motion-kit" -- "$HOME/DEV/paper-motion-kit/.venv/bin/python" -m papermotion mcp
~~~

取消登记用 `claude mcp remove --scope user paper-motion`。Codex 用 `codex mcp add paper-motion --env PYTHONPATH="$HOME/DEV/paper-motion-kit" -- "$HOME/DEV/paper-motion-kit/.venv/bin/python" -m papermotion mcp`。其他支持 MCP 的客户端填同样的命令即可。

## 怎么用

直接说想看什么，例如：

- 用我现成的膜，做一张小猫眨眼的卡，放到网页上给我看。
- 山手线换成波浪条纹，周期 4 mm，让我看看盖上膜的样子。
- 我刚调的这套，再把缝放宽一点。

工作室没开时会自动启动并打开网页。网页已经开着时，两秒内自动切到新方案。如果正在改自己的图或参数，只会弹出“AI 送来了……”，点“看看”才切换。方案留在底部卡片列表最前面，标着 AI，可以照常调参数、检查、下载打印稿。右侧能恢复成 AI 的参数，也能移走这套。

## 接口

|工具|作用|
|---|---|
|`guide`|膜的规格、参数范围、画每一张的规则、现有 28 张卡|
|`show_plan`|保存方案并显示在网页上，返回地址、逐张检查和预览图|
|`plans`|列出或重新显示存过的方案|
|`on_screen`|读网页上此刻的参数，包括用户刚调过的|

画面有三种来源：`cards` 用现有的卡，`frames` 用本机图片，`svg` 由 AI 直接画。SVG 用 macOS 自带的 sips 转成图，其他系统请传 PNG。不认识的参数、改不了的参数、张数不对都会报错，不会悄悄忽略。返回的检查是网页“检查”里逐张对比的那一部分，不含 VGG。

不支持 MCP 的 AI 可以写一个 JSON 再执行命令，效果相同：

~~~json
{"title": "波浪山手线", "note": "往右拉。", "cards": ["13"], "view": "full",
 "settings": {"mode": "slide", "pitch": 4, "opening": 0.9, "formula": "3*sin(4*pi*x)"}}
~~~

~~~sh
.venv/bin/python -m papermotion show 方案.json
~~~

## 数据

每套方案一个文件夹，在 `plans/`，内有 `plan.json` 和每一张 PNG。`plan.json` 就是普通的工作室工程，`papermotion build` 可以直接生成打印包。更新和移走的旧方案都放进 `plans/.removed/`，不会删除。接口没有删除功能。

工作室只监听本机，拒绝其他网站读写方案。AI 的说明按纯文字显示。SVG 不能带脚本或引用外部文件。

环境变量：`PAPER_MOTION_PORT` 改端口，`PAPER_MOTION_PLANS` 改存放位置，`PAPER_MOTION_NO_BROWSER=1` 不自动打开浏览器。

测试：`.venv/bin/python -m unittest tests.test_plans` 和 `node tests/plans.cjs`。
