# wechat-creator

把公众号文章链接，写成 **kgty 的公开日记**；需要时也可以切成 **Agent乘百式工具手记**。

A DeepSeek Harness skill plugin for turning WeChat article links into original, image-rich public-diary posts or practical tool field notes.

![示例封面](examples/assets/cover.jpg)

## 它能做什么

- **抓取**：用本地 Python 抓取 `mp.weixin.qq.com/s/...` 文章，保留标题、账号、时间、正文和配图；图片自动转成 jpg/png，方便嵌入 Word。
- **整批抓取**：加 `--follow-previous` 可以沿文章页的 `pre_article_link` 走同一个合集/上下篇链，适合先读一个账号的一批文章，再提炼风格；它不是账号全部历史。
- **改写**：按“kgty 的公开日记”的第一人称、日期感、短段落和“先事实后判断”风格重写；也支持 Agent乘百式的场景、编号段、对话、口径和边界写法。支持 500 字以内、1000 字左右等长度要求，也支持换成自己的系列名和口吻。
- **做图**：内置封面脚本，支持左右双图、深色渐变底、品牌 kicker、日期、左右大字和底部标题；没有图片时也能生成纯文字封面。
- **成稿**：把文章打包成 Word、自包含 HTML、Markdown 和 ZIP；Word 含封面、图注、页脚页码和可选的“发布备注”页。
- **验收**：提供字数统计和排版脚本。

它默认是 **技能（skill）**，不是一键生成器：文章的观点、措辞和取舍仍由 Agent 在加载技能后完成。这样每次写出来的内容可以不同，也能针对用户给的角度调整。

## 安装

需要 DSH `0.3.0-rc.1` 或兼容版本。

```sh
git clone https://github.com/tlz111/wechat-creator.git
```

然后在 DSH 里：

1. 打开 **Plugins**（插件）。
2. 选择 **Add plugin**（添加插件），选中 `wechat-creator` 目录。
3. 安装后，新会话里输入 `/wechat-creator`，或直接给 Agent 发公众号链接并说明要求。

这个包是 Host-only 技能插件，没有 npm 依赖、不需要构建；本地目录安装会链接当前 checkout。

## 使用

直接给链接、长度和角度即可：

```text
/wechat-creator
把这两篇写成 kgty 的公开日记，500 字以内，带图：
https://mp.weixin.qq.com/s/...
https://mp.weixin.qq.com/s/...
```

或者：

```text
把这四篇合成一篇第二篇，1200 字左右，面向普通读者。
标题要克制一点，别写成通稿。
```

也可以指定实测风格：

```text
/wechat-creator
按 Agent乘百式工具手记写，1500 字左右，带步骤和边界：
https://mp.weixin.qq.com/s/...
```

想先读一个账号的一批文章、再决定风格时：

```powershell
python assets/scripts/fetch_wechat.py --out output/account-archive `
  --follow-previous --max-articles 120 --no-images --delay 0.7 `
  "https://mp.weixin.qq.com/s/..."
```

`--follow-previous` 只跟随文章页自带的上一篇链接，通常覆盖同一个合集/系列，不等于账号全部历史；历史消息页要求微信客户端时，不要绕过验证，按实际拿到的样本总结。

没有指定时的默认值：

| 项目 | 默认 |
|---|---|
| 品牌/署名 | `kgty 的公开日记` / `kgty` |
| 风格 | 默认 kgty 公开日记；可切 Agent乘百式工具手记 |
| 视角 | 第一人称公开日记 |
| 读者 | 对 AI、科技感兴趣的普通读者 |
| 长度 | 日记 800—1200 字；工具实测 1500—3000 字；用户给了上限就执行上限 |
| 输出 | DOCX + HTML + Markdown + ZIP |
| 图片 | 封面 + 日记 1—3 张正文图，实测 3—6 张 |
| 封面 | 1080×608 |

## 生成的文件

一次任务通常在一个工作目录里产出：

```text
<work>/
  content.json              # 稿件源文件
  index.json                # 抓取索引
  articles/                 # 抓到的原文（txt/json）
  images/                   # 抓到的配图
  assets/
    cover.jpg               # 封面
    ...                     # 正文图
  <name>.docx
  <name>.html
  <name>.md
  <name>.zip                # docx + html + md + assets + content.json
```

`content.json` 使用简单的 block 结构：

```json
{
  "meta": {
    "kicker": "kgty 的公开日记",
    "title": "标题",
    "subtitle": "导语",
    "byline": "2026.12.20｜kgty",
    "author": "kgty",
    "footer": "kgty 的公开日记"
  },
  "blocks": [
    {"type": "image", "path": "assets/cover.jpg", "width_cm": 16.4},
    {"type": "p", "text": "正文；**加粗**用两个星号"},
    {"type": "h2", "number": "01", "title": "小标题"},
    {"type": "bullets", "items": ["要点一", "要点二"]},
    {"type": "box", "title": "划重点", "lines": ["一行"]},
    {"type": "keyline", "text": "单独成段的重点句"},
    {"type": "note", "text": "小号来源/声明"},
    {"type": "dialogue", "turns": [
      {"who": "我", "text": "提示词或问题"},
      {"who": "AI", "text": "回复或结论"}
    ]}
  ]
}
```

完整示例见 [`examples/sample.json`](examples/sample.json)。

## 内置脚本

脚本在 `assets/scripts/`，由 Agent 通过技能指令调用：

| 脚本 | 作用 |
|---|---|
| `fetch_wechat.py` | 抓取一个或多个公众号文章，输出正文、索引和本地图片；`--follow-previous` 可沿上一篇链接抓合集 |
| `make_cover.py` | 用一张或两张图片生成 1080×608 封面；无图时生成深色渐变底 |
| `build_article.py` | 从 `content.json` 生成 DOCX、HTML、Markdown、ZIP，并报告字数 |
| `count_chars.py` | 统计汉字数与不含空白的字符数，可用于检查 500/1000 字上限 |

快速试跑：

```powershell
# 1) 抓文章
python assets/scripts/fetch_wechat.py --out output/2026-12-20 "https://mp.weixin.qq.com/s/..."

# 1b) 沿上一篇链接抓一个合集（示例，不保证覆盖账号全部历史）
python assets/scripts/fetch_wechat.py --out output/account-archive `
  --follow-previous --max-articles 120 --no-images --delay 0.7 `
  "https://mp.weixin.qq.com/s/..."

# 2) 生成示例封面
python assets/scripts/make_cover.py --out examples/assets/cover.jpg `
  --kicker "kgty 的公开日记" --date "2026.12.20" `
  --left-label "公众号" --left-word "素材" `
  --right-label "kgty" --right-word "日记" `
  --bottom "wechat-creator"

# 3) 用示例 JSON 打包
python assets/scripts/build_article.py --content examples/sample.json --out examples/output

# 4) 数字数
python assets/scripts/count_chars.py --file examples/sample.json --max 500
```

## 依赖

- DSH `0.3.0-rc.1`（`engines.dsh: ^0.3.0-rc.1`）
- Python 3.10+，需要：
  - `lxml`（解析微信 HTML）
  - `Pillow`（图片转换、封面）
  - `python-docx`（Word 排版）

DSH Desktop 的 **工作区依赖** 已经包含这些库。技能会先让 Agent 调用 `load_workspace_dependencies`，用返回的 Python 运行脚本；如果用户/项目在 `AGENTS.md` 里指定了别的 Python，则优先遵循用户环境。插件本身**不会**安装 Python 包或改全局环境。

## 限制与注意

- **微信验证页**：脚本请求的是公开移动端页面，不处理交互式验证码。遇到“环境异常”时，让用户粘贴正文，或换网络重试；不要写绕过验证的代码。
- **合集链不是全量**：`--follow-previous` 只跟随文章页的上一篇链接，通常覆盖一个合集或系列；公众号历史消息页可能需要微信客户端登录。做风格总结时要写明样本篇数、日期和缺失范围。
- **图片版权**：抓到的图片版权归原作者/公众号。技能会要求保留来源，但正式发布前仍需用户确认授权，或替换为自有素材。
- **事实核对**：AI 宣称解决数学难题、模型“超过”谁这类消息，正文必须用“宣称 / 待验证 / 尚待同行评议”，不能写成“已解决”。技能里有这条红线，但最终仍需人工复核。
- **实测边界**：没有做过的操作不要写成“实测”；假设场景要标注；官方说法、个人体感和估算要分开写。
- **图片格式**：GIF 只取第一帧；WebP/GIF 会转成 PNG/JPEG，方便 Word。
- **写作质量**：技能负责流程、结构、字数和红线；观点与文风由 Agent 和用户共同决定。建议发布前通读一遍，删掉不像“人话”的句子。
- **不包含原始文章素材**：仓库只带示例封面和示例文本，不包含任何公众号文章正文或他人图片。

## 仓库结构

```text
wechat-creator/
  package.json
  cordis.patch.yml          # 注册 Host 插件行
  index.js                  # 注册 wechat-creator 技能
  icon.svg
  locale/                   # 插件管理页的中英文标题/描述
  assets/
    SKILL.md                # 技能说明书（Agent 会加载）
    scripts/                # 抓取、封面、排版、计数
    templates/              # content.example.json、diary-style.md、agent-chengbai-style.md
  examples/
    sample.json
    assets/cover.jpg
  tests/
    test_plugin.mjs
```

## 开发与测试

```powershell
# 插件注册测试
node --test tests/test_plugin.mjs

# 示例排版测试
python assets/scripts/build_article.py --content examples/sample.json --out examples/output

# 封面脚本测试（无图、渐变底）
python assets/scripts/make_cover.py --out examples/assets/cover.jpg `
  --left-label "公众号" --left-word "素材" `
  --right-label "kgty" --right-word "日记" `
  --bottom "wechat-creator"
```

修改 `assets/SKILL.md` 后不需要构建；插件在每次加载技能时会重新读取（本地目录安装会链接 checkout）。

## License

MIT © kgty

---

## English

`wechat-creator` is a DeepSeek Harness skill plugin. Give it one or more WeChat article links and a target length/tone; the agent fetches the articles and images with the bundled Python scripts, writes an original kgty-style public-diary post or an Agent乘百-style tool field note, builds a branded cover, and packages Word, self-contained HTML, Markdown, and ZIP files. `--follow-previous` walks the linked previous-article chain, which is useful for reading a whole collection before writing; it is not a guarantee of the account's full history.

Install it by adding the cloned directory through **Plugins > Add plugin**. Invoke it with `/wechat-creator`. The plugin has no npm dependencies; it relies on the workspace Python (lxml, Pillow, python-docx). WeChat verification pages, image rights, and factual verification remain the user's responsibility.
