---
name: wechat-creator
description: Turn WeChat article links into original kgty-style public-diary posts. Use when the user gives mp.weixin.qq.com links and wants a 公众号 article, diary entry, digest, or DOCX/HTML package. Fetches articles and images, rewrites without copying, builds a branded cover, and packages DOCX/HTML/Markdown. Invoke with /wechat-creator.
---

# 公众号创作器（wechat-creator）

把公众号文章链接，写成**原创、可发布、带图**的公开日记。默认品牌是 **kgty 的公开日记**，但用户可以改用别的系列名、口吻和长度。

## 什么时候用

- 用户发来 `mp.weixin.qq.com/s/...` 链接，要求“改写”“仿写”“写成日记”“做一篇公众号”“出 500/1000 字版本”。
- 用户只给链接、没给角度：先抓原文，再提出一个明确角度，不要三篇拼凑成摘要。
- 用户给了“第二篇”“继续写”：沿用系列品牌、日期和栏目格式；必要时用一句话回扣上一篇。

## 默认值（用户没指定时）

- **品牌/署名**：`kgty 的公开日记`，署名 `kgty`。
- **视角**：第一人称公开日记，不是新闻通稿；有日期、有“我”的判断。
- **读者**：对 AI / 科技感兴趣的普通读者，少用行业黑话。
- **长度**：800—1200 字；用户给了上限（如 500 字、1000 字）就严格执行。
- **输出**：`docx` + `html` + `md` + `zip`；封面 1080×608；正文图 1—3 张。
- **语气**：克制、具体、有一点自己的态度；不喊口号，不替读者下结论。

## 工作流

### 1. 先确认缺什么

只需要问真正缺失的信息：链接、目标长度、品牌、是否要图片。能默认的就别反复追问。用户说“第二篇”时，先看上一版的文件名、日期和品牌，保持连续。

### 2. 抓取原文和配图

用 `load_workspace_dependencies` 拿到工作区 Python（需要 `lxml`、`Pillow`、`python-docx`）。本技能脚本在技能资源目录的 `scripts/` 下（路径见技能加载结果）。

```powershell
& "<python>" "<skill-resource>/scripts/fetch_wechat.py" `
  --out "<work>/2026-12-20-slug" `
  "https://mp.weixin.qq.com/s/..." "https://mp.weixin.qq.com/s/..."
```

脚本会产出：

- `index.json`
- `articles/01.json`、`articles/01.txt`（标题、账号、发布时间、正文、`[[IMG:n]]` 标记）
- `images/01/...`（已转成 jpg/png，方便嵌入 Word）

微信有时会返回“环境异常”验证页。此时不要硬撞：让用户粘贴正文，或用 `web_fetch` 取正文；图片可让用户提供。不要绕过交互式验证。

### 3. 先读，再决定角度

读 `articles/*.json` 和 `index.json`，同时看图片。至少回答：

- 这条新闻真正的新东西是什么？哪个数字/画面/引语最值得写？
- 哪些是**已确认**，哪些只是**宣称**？谁还没验证？
- 和三篇链接放在一起看，有没有一个更大的转折？
- 普通读者为什么要关心？能给出什么判断或行动？

改写时只用事实、数据和必要短引；**不复制原文段落**。如果一个观点很好，用自己的话说一遍，并标注来源。

### 4. 写成 kgty 公开日记

先读 `templates/diary-style.md`，再写。硬性要求：

- **第一人称**，开头从具体的事切入，结尾落在一个问题上。
- **日期/署名**：用用户所在时区的真实日期；注意星期。
- **先事实后判断**：数字、来源、时间写清楚。
- **未验证就标注**：AI 宣称解决数学难题、模型“超过”谁，一律用“宣称 / 待验证 / 尚待同行评议”，不要写成“已解决”。
- **短段落**：每段 2—4 行；一个重点句可单独成段。
- **不编造**：不编数据、不编引语、不编经历。缺信息就删或问。
- **500 字以内**：4—6 段、1 张正文图；只留一个核心矛盾 + 一个判断 + 一个行动。
- **1000 字左右**：6—10 段、2—3 张图；可以多讲一个反例或冷水。
- **标题**：具体、有张力，但不要和原文标题雷同；少用“震惊”“炸裂”这类空词。

### 5. 做图

封面用 `scripts/make_cover.py`。默认 1080×608，左右两张图，叠加大字和一个底部栏。

```powershell
& "<python>" "<skill-resource>/scripts/make_cover.py" `
  --left "<work>/images/01/01.jpg" --right "<work>/images/02/02.jpg" `
  --kicker "kgty 的公开日记" --date "2026.12.20" `
  --left-label "OpenAI" --right-label "数学界" `
  --left-word "宣称" --right-word "待验证" `
  --bottom "OpenAI × BSD 秩猜想" `
  --out "<work>/assets/cover.jpg"
```

- 没有合适图片时，省略 `--left/--right`，脚本会用深色渐变做底。
- 字体自动找系统中文字体；找不到就传 `--font-bold` / `--font-regular`。
- 正文图从 `images/` 里选 1—2 张；图注写来源。
- 图片版权归原作者/账号；正式发布前让用户确认授权，或在图注中保留来源。

### 6. 写 `content.json`

以 `templates/content.example.json` 为模板，放到工作目录。图片路径相对 `content.json`，构建时会复制到输出的 `assets/`。

```json
{
  "meta": {
    "kicker": "kgty 的公开日记",
    "title": "文章标题",
    "subtitle": "一句导语",
    "byline": "2026.12.20｜kgty",
    "doc_title": "Word 文档标题",
    "author": "kgty",
    "footer": "kgty 的公开日记",
    "html_title": "网页标题",
    "appendix_title": "发布备注（发布前请删除）",
    "appendix": ["第一行备注", "第二行备注"],
    "output_name": "2026-12-20-slug",
    "notice": "可选：打包说明"
  },
  "blocks": [
    {"type":"image","path":"assets/cover.jpg","width_cm":16.4,"caption":""},
    {"type":"p","text":"正文；**加粗**用两个星号"},
    {"type":"h2","number":"01","title":"小标题"},
    {"type":"bullets","items":["要点一","要点二"]},
    {"type":"box","title":"划重点","lines":["一行","两行"]},
    {"type":"keyline","text":"单独成段的重点句"},
    {"type":"note","text":"小号来源/声明"}
  ]
}
```

可用 block：`p`、`h2`、`bullets`、`box`、`keyline`、`note`、`image`。`image` 的 `width_cm` 默认 15；`caption` 为空时 Word/HTML 不显示图注，Markdown 用“配图”作 alt。

### 7. 计数、构建、验收

```powershell
& "<python>" "<skill-resource>/scripts/count_chars.py" --file "<work>/content.json" --max 500
& "<python>" "<skill-resource>/scripts/build_article.py" --content "<work>/content.json" --out "<work>"
```

`count_chars.py` 的 `visible.chars` = 标题、署名、正文、图注的非空白字符；`body.chars` 不含图注。用户只说“500 字以内”时，优先两个都不超；若用户明确只算正文，再按正文口径。

`build_article.py` 会生成：

- `<name>.docx`：Word 排版稿，含封面、正文、图注、可选附录。
- `<name>.html`：图片已内嵌的预览版。
- `<name>.md`：Markdown 源稿。
- `<name>.zip`：docx、html、md、`assets/`、`content.json`。

**必须做视觉验收**：加载 `office` 技能，用 `document_render` 渲染 docx，检查标题是否单字换行、图片是否溢出、附录是否溢出成空白页。必要时缩短标题、调 `width_cm` 或删减附录。不要只凭“文件已生成”就交付。

### 8. 交付

- 用 `present` 交付 docx、html 和 zip（最多 4 个文件）。
- 在最终回复里贴出标题、开头、结尾和文件链接。
- 提醒用户：配图授权、事实核对、发布前删除“发布备注”。
- 如果用户只要纯文本，直接给正文，不必生成文件。

## 红线

- 不复制原文段落；不冒充原作者观点；不编造引语或数据。
- 不把“宣称”写成“已证实”；不把“AI 说它证了”写成“数学界已认定”。
- 不使用无授权图片冒充自有素材；保留来源。
- 不绕过微信的交互式验证页。
- 不泄露、不猜测用户的私密信息；公开日记的“我”只写用户明确给出的经历。

## 风格备忘

完整风格表在 `templates/diary-style.md`。一句话：**像人在夜里记下今天最想记住的一件事，而不是像公关稿总结一场发布会。**
