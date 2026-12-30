# 朝代服化道考据与角色声线锁死圣经（防穿帮 / 防换脸 / 防串音）

写实 AI 历史大片一旦把宋代官帽画成清代顶戴、或同一角色切镜后男中音变年轻小生，评论区立刻出戏。写母图与视频提示词时必须查表锁死。

---

## 1. 常用朝代服化道英文锚点词速查

| 朝代 | 文官 / 士大夫标准锚点 | 武将 / 帝王标准锚点 | 严禁混入的穿帮元素 |
|---|---|---|---|
| **战国** | `Warring States period (3rd century BC) cross-collar curved-hem deep robe (战国曲裾深衣) with wide sleeves and broad silk sash, hair in a neat topknot with a small dark cap` | `Warring States leather lamellar armor (战国皮甲) laced with cord, bronze straight sword; king in dark patterned silk robe with jade pendants at the sash` | 汉代进贤冠、宋明官帽、铁片重甲、明清龙袍 |
| **秦汉** | `Qin/Han Dynasty black-and-red shenyi cross-collar wide-sleeve robe (汉代交领深衣), tall dark JinXian crown (进贤冠)` | `dark iron lamellar armor (汉代玄甲札甲) with red tassel ties, bronze/iron straight Han jian sword` | 明清团龙补子、清代剃发辫子、网游发光塑料肩甲 |
| **大唐** | `Tang Dynasty round-collar crimson/dark-purple official robe (唐制圆领袍) with leather belt, black soft-winged Futou cap (软脚幞头)` | `Tang golden-bronze Mingkuang armor (唐代明光铠) with chest twin round plates, curved Tang hengdao saber` | 宋代长直硬展脚幞头、清代马褂 |
| **两宋** | `Song Dynasty wide-sleeved purple/crimson official robe (宋制紫袍官服), black long straight stiff-winged Zhanjiao Futou hat (宋代长直展脚幞头)` | `heavy Song Buhujia iron scale armor (宋代步人甲), Song child/adult emperor in pale/bright yellow Song dragon robe with black Tongtian crown` | 元代皮帽辫发（除非拍元军对戏）、仙侠披发 |
| **蒙元** | `Yuan Dynasty Zhisun brocade robe (质孙服) trimmed with dark sable fur, fur-brimmed Mongol court hat, braided side locks` | `heavy leather-and-iron lamellar steppe armor, fur helmet with iron nasal guard` | 汉制展脚幞头 |
| **大明** | `Ming Dynasty round-collar scarlet/blue official robe with square rank badge on chest (明制圆领补服), black gauze乌纱帽 winged cap` | `Ming bright steel brigandine/scale armor (明代布面铁甲/山文甲) with red helmet plume, embroidered flying-fish robe (飞鱼服)` | 清代金钱鼠尾辫、现代西式皮带扣 |

战国这一行是后补的，还没实际拍过，用之前先查资料。表里没有的朝代也一样：先查，不要套相近的朝代。

---

## 2. 长片「多状态角色母图」命名规范（2.5–5 分钟长片必备）

超过 2 分钟的长片里，主角往往经历命运转折（如：风光上朝 → 贬官流放 / 下狱受刑）：
- 先生成 `CHAR_01A_COURT`（朝堂官服态三视图）；
- 生成 `CHAR_01B_PRISON`（死牢破囚衣带伤态三视图）时，将 `CHAR_01A_COURT` 作为参考图喂入，提示词写明 `EXACT SAME actor face, bone structure, age, and beard as reference image, now wearing tattered grey hemp prisoner robes with dried blood scratch on cheekbone`。
- 生视频时，第 1–2 幕只挂 `CHAR_01A_COURT`，第 3–4 幕只挂 `CHAR_01B_PRISON`，尽量保持同一张脸，也不会串衣服（我们拍老少两张脸，像是像，但没到一模一样）。

---

## 3. 原生对白「角色声线锁（VOICE LOCK）」模板库

每条有台词的视频提示词里，都要原样粘贴对应角色的 `VOICE LOCK`，放在台词后面、`STRICTLY NO background music…` 那句前面。没有合适的就照格式写一条，全片同一个人只用同一条：

- **悲壮权臣 / 士大夫（45–55 岁，如陆秀夫、文天祥、左宗棠）**：
  `VOICE LOCK: Hoarse, weathered, deeply dignified 48-year-old Chinese male scholar voice, burning with restrained tears and unyielding iron resolve, authentic historical drama actor delivery.`
- **威严老帝王（60–70 岁，如忽必烈、朱元璋晚年）**：
  `VOICE LOCK: Deep, commanding, resonant 65-year-old aged emperor Mandarin male voice, slow deliberate imperial authority.`
- **壮年君主（40–55 岁，如匈奴单于、秦昭襄王）**：
  `VOICE LOCK: Deep, commanding, rough 50-year-old king Mandarin male voice, slow deliberate authority.`
- **年轻使臣 / 文官（30–40 岁，如蔺相如、壮年苏武）**：
  `VOICE LOCK: Firm, resonant, dignified 40-year-old Chinese male official voice, unyielding iron resolve, authentic historical drama actor delivery.`
- **年幼少帝 / 乱世孩童（7–11 岁，如宋少帝赵昺、王二小）**：
  `VOICE LOCK: Authentic trembling 8-year-old Chinese boy child voice choked with tears, STRICTLY real child vocal timbre, NEVER adult male voice.`
- **悲痛妇孺 / 诀别发妻（25–38 岁）**：
  `VOICE LOCK: Gentle, tear-choked 30-year-old Chinese woman voice trembling with heartbreak and quiet courage.`
- **沙场老将 / 传令兵嘶吼**：
  `VOICE LOCK: Urgent, battle-hoarse 40-year-old Chinese soldier Mandarin shout over battlefield noise.`
