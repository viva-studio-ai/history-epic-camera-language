---
name: history-epic-camera-language
description: 把一个历史故事拍成 1 分钟左右、有对白的 16:9 写实古装短片，重点是用镜头讲故事。包括查史实、写分镜、出人物和场景图、逐镜出视频、听审、剪辑、配乐和片尾字。用 Google Flow 浏览器生成。用户说「拍一条历史短片」「AI 历史大片」「古装 AI 视频」「把某某典故拍成短片」，或者说「我的 AI 短片像一段一段拼的」时使用。
---

# 历史短片 · 镜头语言版

在 DDJCXX（硅基废话）的 `history-epic-cinema-studio`（MIT）上改的。人物锁脸、朝代服装、避开多音字、配乐、名牌、片尾字沿用原版；镜头设计、先图后视频、按内容定时长、声画错开的剪辑，是这一版加的。

## 开始之前

先跟用户说清楚这几件事，一次问完：

1. 拍哪个故事。没想好就推荐两三个大家都听过、史书有记载的。
2. 多长。默认 60–70 秒（含片尾字），15–18 个镜头。要 2 分钟以上、带说书旁白的长片，见最后一节。
3. 用 Google Flow 生成，用户自己登录好浏览器，操作见 `references/flow_browser_sop.md`。走 Gemini API 的脚本这一版没带，原版仓库里有，我们没测过。
4. 大概花多少。打开界面看清楚一条视频多少积分、余额多少，按「要新拍的镜头数 × 单价 × 1.3」报给用户。**用户同意之前，不点任何要扣费的生成，出图要扣费的也算。**

登录、验证码、付款都由用户自己来。碰到人机校验或者「异常活动」提示，停手告诉用户，不要绕。

模型名字和价格会变，以界面上看到的为准。

依赖：Python 3.10+，`numpy scipy opencv-python pillow`，还有 `ffmpeg`、`ffprobe`。

在 Mac 上命令多半叫 `python3`，下面统一这么写。

建一个项目文件夹，里面放 `assets/`（图）、`clips/`（视频）、`output/`（成片）。下面的命令里，`<skill>` 是这个 skill 所在的文件夹。

## 第 1 步 查史实，写故事

1. 找到史书原文，记下出处。人名、年份、季节、谁说了什么，都对一遍。
2. 用三句话写出故事：他要什么，谁拦着他，最后怎么样。
3. 写台词。整条片子 5–7 句，一句 8–12 个字，说大白话。避开容易念错的字，名单在 `references/pitfalls_and_fixes.md`。
4. 台词是编的，简介里就要写「剧情演绎」。

## 第 2 步 写分镜

**先读完 `references/camera_language.md`，再动笔。** 存成项目文件夹里的 `分镜.md`。每个镜头写一行：作用、景别、机位和运动、一个动作、声音、成片里用几秒、怎么接下一个。

写完自己查一遍，有一条不过就改：

- [ ] 第一个镜头交代了谁、在哪、什么时候，而且没有人在画面里说话
- [ ] 没有连着三个同样大小的画面（「只变一样东西」的那组除外）
- [ ] 至少有一处，台词没说完就切到听的人
- [ ] 至少有一处，声音跨过了切换点
- [ ] 去掉小字，也看得出时间过去了多久
- [ ] 主角最后怎么了，画面里看得到，不是全靠片尾字交代
- [ ] 没有在同一个地方连着待 20 秒以上
- [ ] 高潮那句台词前面，有一个不说话的镜头
- [ ] 每个镜头只有一个动作

把分镜给用户看，点头了再往下走。改文字不花钱，改视频花钱。

## 第 3 步 出人物图和场景图

1. 每个人物一张三视图。同一个人有两个样子（年轻和年老、朝服和囚衣），第二张要拿第一张当参考去改，脸才不会变。
2. 每个地点一张场景图。反复出现的重要道具（节杖、玉璧）也单独出一张。
3. 人物图和场景图的提示词，照 `templates/project_manifest.wentianxiang_70s.json` 里 `assets` 那部分写。朝代服装的英文写法在 `references/dynasty_costume_and_voice_bible.md`。
4. 逐张看：朝代对不对，有没有多出来的字，头发胡子颜色对不对。

## 第 4 步 每个镜头先出一张静止图

挂上人物图和场景图，出这个镜头的第一帧。看着对了再往下走，不对就改一句重出。

只变一样东西的那组镜头（比如同一根节杖，三个年头），拿第一张图去改，不要重新写。没台词的镜头，提示词范例都在 `templates/prompts.suwu_shots.json`：带 `_IMG` 的是静止图，不带的是视频。

## 第 5 步 把图变成视频，逐条检查

1. 用静止图当首帧。时长按内容选，不要一律 8 秒。
2. 每条提示词末尾都写：`STRICTLY NO background music, NO subtitles, NO text, no letterbox bars`。
3. 有台词的，写清楚是谁说、用什么声音说，台词原样写进去。范例在 `templates/project_manifest.wentianxiang_70s.json` 的镜头部分，声音的写法在 `references/dynasty_costume_and_voice_bible.md`。顺序是：画面和动作、台词、`VOICE LOCK`、最后才是上面那句 `STRICTLY NO…`。
4. 换下一个镜头之前，清空上一个镜头的参考图。
5. 每出一条就检查一条：听台词有没有念错、吞字；看方向、数量、黑边。毛病对照表在 `references/camera_language.md` 第 6 节。
6. 记账：每条花了多少积分，重拍的写明原因。快到用户同意的数了，先停下来问。

你听不了声音，就用语音识别（比如 whisper）核对台词，再请用户听一遍，不要说自己听过。

## 第 6 步 剪辑

1. 复制 `templates/cut.suwu_62s.json` 到项目文件夹，改名 `cut.json`，换成自己的镜头。每一项的意思写在 `scripts/cut_film.py` 开头。
2. 剪：

   ```bash
   python3 <skill>/scripts/cut_film.py cut.json -o output/film.mp4
   ```

3. 脚本会打印每个镜头从第几秒开始，也会提醒哪条有黑边。
4. `climax` 写高潮在第几个镜头、源片第几秒，配乐在那里起来。不要配乐就写 `"score": false`。
5. 合成的二胡和人声默认关着。想试，把 `scripts/assemble_history_epic.py` 里的 `LEAD_MELODY` 改成 `1`。

## 第 7 步 检查，交片

1. 每 2 秒截一张，拼成一张大图：`ffmpeg -i output/film.mp4 -vf "fps=1/2,scale=480:-2,tile=6x6" -frames:v 1 output/sheet.png`。看字幕有没有变成线或方块，名牌有没有挡脸，颜色搭不搭。
2. 按正常速度从头放一遍，请没看过的人看，只问一句：「讲的是什么故事？」答不出来，先改剪辑，再考虑重拍。
3. 一眼看得出来的毛病要修；要暂停、放大才看得出来的，不用再花积分。
4. 交给用户：成片、一共花了多少积分、台词出处、还剩什么没修。提醒用户发布时标「AI 制作」。

## 要拍 2 分钟以上，或者要说书旁白

这部分沿用原版流程，我们没有用它拍过长片。

- 清单格式：`templates/project_manifest.longform_hybrid_3min.json`（只是节选，5 个镜头，看格式用）；一分钟左右的：`templates/project_manifest.wentianxiang_70s.json`。
- 旁白：`python3 <skill>/scripts/build_narration.py project_manifest.json`（要装 `edge-tts`）。
- 一次合成，带封面：`python3 <skill>/scripts/assemble_history_epic.py project_manifest.json -o output/final_1080p.mp4`。
- 选题参考：`templates/topic_blueprints.json`。
