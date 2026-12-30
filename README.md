# 历史短片 · 镜头语言版

给 AI Agent 用的 skill：从一个历史故事，做到一条 1 分钟左右、有对白的 16:9 短片。

这是在 [DDJCXX（硅基废话）的 history-epic-cinema-studio](https://github.com/10291124jcjc-dotcom/history-epic-cinema-studio) 上改的。锁脸、朝代服装、避开多音字、配乐、名牌、片尾字，都是原作者做的，很好用。我们拿它拍了一条《苏武牧羊》，发现能拍出来，但镜头是一段一段拼的，所以补上了「镜头怎么讲故事」这一块。

## 多了什么

- **镜头语言**：写分镜前要答的 4 个问题，和 6 条做法。见 `references/camera_language.md`。
- **先出图，对了再变视频**：少花冤枉积分。
- **时长按内容定**：不再一律 8 秒。
- **新的剪辑脚本** `scripts/cut_film.py`：声音能比画面早来、晚走，能推近、放慢、加时间地点小字，会提醒黑边。
- **修了几处**：片尾字没居中，修好了；在苹果电脑上字幕会糊成一条线，现在找得到中文字体，找不到会直接报错；电脑合成的二胡和人声默认关掉，想要就把 `assemble_history_epic.py` 里的 `LEAD_MELODY` 改成 `1`。

## 我们拍《苏武牧羊》的账

| | 原流程 | 镜头语言版 |
|---|---|---|
| 镜头 | 9 个 | 18 个（9 个是新拍的） |
| 积分 | 196 | 又花 99 |
| 成片 | 60 秒 | 62 秒 |

只拍过这一个故事。积分是账户余额实际减少的数，时间是 2026 年 12 月，里面含重拍和对照用的几条。原流程那次提交了 12 条，按页面标价（每秒 3 积分）算应该是 246，实际只扣了 196，差在哪没查清，做预算请按标价算。

## 怎么用

1. 把这个文件夹放进你的 Agent 的 skills 目录（Claude Code 是 `~/.claude/skills/`）。
2. 装好 `ffmpeg`，再装 Python 依赖：`python3 -m pip install numpy scipy opencv-python pillow`，要说书旁白再加 `edge-tts`。Mac 上提示不让装的话，先建一个独立环境：`python3 -m venv ~/venv-film && source ~/venv-film/bin/activate`，再装。
3. 跟 Agent 说：「用历史短片镜头语言版，拍一条苏武牧羊。」

你需要一个能用 Google Flow 的账号。出视频要扣积分，Agent 应该先告诉你大概多少。原版还有一套走 Gemini API 的脚本，我们没测过，这一版没带，需要的话去原仓库拿。看代码，它可能一直等、扣了费却拿不到片子，先小额试一条。

## 目录

- `SKILL.md`：Agent 照着做的步骤
- `references/`：镜头语言、朝代服装、踩过的坑、Flow 怎么操作
- `templates/`：剧本清单、《苏武牧羊》的剪辑表和部分提示词
- `scripts/`：剪辑、配乐、旁白、抽尾帧。同名成片会直接覆盖，要留旧的先改名
- `assets/fonts/`：片尾字用的毛笔字体

## 署名和许可

MIT。原版权归 DDJCXX，见 `LICENSE`。字体「马善政楷书」用 SIL OFL 许可，见 `assets/fonts/OFL.txt`。用到的别人的东西都列在 `THIRD_PARTY.md`。

人物台词是按史书意思编的白话。发布的时候，请写明「AI 制作」和「剧情演绎」。
