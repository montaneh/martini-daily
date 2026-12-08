# 马天尼DAILY

一个无需安装依赖的静态网站原型，借鉴日报型内容站的“侧栏索引 + 每日一期 + 分类段落 + 内容卡片”信息架构，但视觉、品牌、文案和代码均为重新设计。

## 运行

直接打开 `index.html` 即可使用。更推荐在本目录启动静态服务器：

```bash
python3 -m http.server 4173 --bind 127.0.0.1
```

然后访问 `http://127.0.0.1:4173`。

## 品牌字标

「马天尼」的三字字标采用自绘的几何窄体，与 Barlow Condensed 800 Italic 的「DAILY」共用字高、基线和 7° 前倾角。两组字体按字符范围使用同一网页字体名称，随站点提供。[中文字形源码](./fonts/build-han-wordmark.py) · [Barlow](https://github.com/jpt/barlow) · [OFL-Barlow.txt](./fonts/OFL-Barlow.txt)

## 已实现

- 桌面固定侧栏、移动端抽屉式菜单
- 五个分类筛选。脑认知科学包含研究资讯和书籍推荐，瑜伽包含科学、商业和哲学。
- 侧栏日期归档按北京时间计算，默认显示近 7 天已发布的期次。点击 `show more` 展开近 3 个月，`show less` 收回。展开后可用「查看全部」打开 `archive.html`，按月查看所有已收录日期并打开对应期次。
- 上一期 / 下一期切换
- 标题、来源、关键词全文搜索
- URL 保留日期、分类、主题和搜索词
- 每条内容显示原始来源、原始发布日期、证据类型与同行评审状态
- 桌面卡片左侧显示摘要与「阅读原文」按钮，右侧展示原色图片或发布方提供的嵌入式预览。手机端媒体移至卡片底部。点击静态配图可查看出处。
- 「阅读原文」按钮在新标签页打开来源。
- 播客卡片显示嘉宾和时长。「收听本集」直达发布方提供的单集播放器，「单集详情」打开节目页；使用视频封面的卡片也可在网站内播放。
- 书籍与播客卡片的「用 ChatGPT 解读」在新标签页打开 ChatGPT，并带上根据书目或单集生成的中文提示词。播客提示词包含节目来源、嘉宾与时长，请 ChatGPT 核实精彩片段和时间戳，区分嘉宾观点与独立证据。若登录后输入框为空，可展开「查看或复制提示词」，复制后在 ChatGPT 粘贴。
- 黑白页面与鲜亮的草绿色按钮。配图使用来源原色，在线加载，摘要与筛选可离线使用。

## 数据维护

完整归档保存在 `storage/archive.sqlite3` 中。一份期次 JSON 包含 `issue` 和 `articles`，其中 `issue` 填写 `date`、`number` 和 `note`。发布新一期时执行：

```bash
python3 scripts/archive_store.py upsert-issue path/to/issue.json
python3 scripts/archive_store.py export
```

编辑已有期次时，用 `python3 scripts/archive_store.py read-issue YYYY-MM-DD > issue.json` 导出其 JSON。修改后按相同方式写回。每次写回包含该期完整的文章列表。

`articles` 数组中的条目需要提供：

- `issueDate`：收录进哪一期日报
- `category`：五个固定分类之一
- `topic`：填写分类对应的主题，例如脑认知科学的研究资讯或书籍推荐。
- `publishedAt`：原文或所列书籍版本的发布日期（ISO 日期）。采访或讲座采用播出或活动日期时，用 `dateLabel` 标明。
- `book`：仅书籍条目填写作者（`author`）、推荐版本（`edition`）和该版本的 ISBN（`isbn`）。
- `podcast`：仅播客条目填写主持人与嘉宾（`participants`）、时长（`duration`）和发布方的单集收听入口（`listenUrl`）。原始节目页放在 `url`。
- `source` / `sourceType`：来源与来源类型
- `evidence` / `peerReviewed`：证据状态；预印本必须明确标为“预印本”且 `peerReviewed: false`
- `url`：原始页面链接，不使用二次转载链接
- `supportingSource`：可选补充来源，包含 `label` 和 `url`
- `summary`：编辑摘要，应写明关键限制，不夸大因果

在资讯的 `image` 字段填写原图地址（`src`）、替代文字（`alt`）、署名（`credit`）、出处页面（`page`）和使用条款（`license`）。使用图片属于同一主题的资料照或相关研究图时，在署名中写明。用 `display: "contain"` 保持图表、书封和指定原图完整。

发布者提供可公开嵌入的媒体时，可填写播放器地址（`embed`）代替 `src`。方形封面预览用 `display: "square"`。播放器延迟加载且默认停在预览画面。卡片的正文来源行显示署名，图片区下方没有图注。静态图加载失败时页面会收起图片区。外部播放器能否显示取决于发布方、访问地区及浏览器设置。

## 发布

GitHub Pages 从 `main` 分支根目录发布已导出的静态资源。

发布期次时一并提交 SQLite 文件与导出的数据资源。短网址和正式站点共用这些资源。

## 更新机制与限制

首页的 `data.js` 包含最新一期正文、近 7 天的日期索引和分类统计。点击 `show more` 时读取 `data/three-months.js`，点击 `ALL` 进入完整日历时读取 `data/archive.js`。这些索引只含日期、期号等期次信息。往期正文从 `data/issues/` 按期次读取。SQLite 用于维护与导出归档，公开站点由 GitHub Pages 提供静态资源。

星标收藏需要 GitHub 登录。账号收藏按用户保存在 Cloudflare D1，浏览日报、搜索和归档可直接使用。日历与首页只读取账号收藏索引，打开「精选」后才按需读取收藏所在期次。旧的浏览器 IndexedDB 收藏可登录后在「精选」主动导入。每个标签页有自己的登录会话，同一 GitHub 账号登录后可跨设备查看收藏。

## 内容来源说明

网站收录 20 条资讯、3 本书和 5 集播客。科技版包含机构官网、同行评审期刊、权威媒体、X 官方账号和 YouTube 官方频道。X 和 YouTube 条目记录发布者与证据类型，条件允许时附上机构官网作交叉核验。来源与日期详见 [SOURCES.md](./SOURCES.md)。
