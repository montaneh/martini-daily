# 马天尼DAILY · MontaneDAILY

[读今日马天尼日报](https://montaneh.github.io/daily/) · [专题](https://montaneh.github.io/daily/topics/human-enhancement/) · [策展人](https://montaneh.github.io/daily/about/#curator) · [往期](https://montaneh.github.io/daily/archive/)

MontaneDAILY (马天尼日报) is a bilingual daily curated by Montane. I follow research, creative work and emerging products to explore how technology changes the way we think, make music and use our bodies. Each pick includes my reason for choosing it and a link to the original source.

[About & consulting](https://montaneh.github.io/daily/en/) · [Human enhancement](https://montaneh.github.io/daily/en/topics/human-enhancement/) · [Music and interaction](https://montaneh.github.io/daily/topics/ai-instruments/#curator-note)

马天尼DAILY 是 Montane 策展、支持中英双语阅读的日报，以人类潜能增强与人类能力增强（Human Enhancement、Human Augmentation）为编辑主线。栏目涵盖新兴科技、脑认知科学、瑜伽、音乐科技与乐器、时尚与艺术品，以及 AI Thinker Watch。新兴科技、脑认知科学和瑜伽也推荐优质中英文书籍。

[每日书籍推荐](https://montaneh.github.io/daily/daily-books/) · [书籍专题](https://montaneh.github.io/daily/topics/books/) · [AI Thinker Watch](https://montaneh.github.io/daily/ai-thinker-watch/) · [RSS](https://montaneh.github.io/daily/rss.xml) · [Atom](https://montaneh.github.io/daily/atom.xml)

## 阅读与筛选

- 在页脚点「主题」，选择「经典」「复古报纸」或「报纸纹理」。日报记住当前浏览器的选择，归档和详情沿用同一外观。两套报纸主题在宽屏上突出该页第一条内容，其余按原栏目和顺序分栏，窄屏使用单列。报纸标题、正文与日期使用自托管宋体，经典主题沿用原有字体。
- 「报纸纹理」的纸面取自 [Bart Wesolek 的纸面照片](https://unsplash.com/photos/U2j1u4BWrpM)，按 [Unsplash License](https://unsplash.com/license) 随站提供。
- 「报纸纹理」的标题和栏目使用 [朱雀仿宋 v0.212](https://github.com/TrionesType/zhuque/releases/tag/v0.212) 的 WOFF2 子集，保留 [OFL 1.1 许可](fonts/OFL-Zhuque-Fangsong.txt)。正文及超出子集的字符使用报纸宋体。
- 报纸宋体来自 [Noto Serif SC](https://github.com/notofonts/noto-cjk/blob/985fa52c81c1d6692ccdd82bc3656e8fb932fd89/google-fonts/NotoSerifSC%5Bwght%5D.ttf)，以 400–800 可变字重覆盖常用简体汉字、日报补充字形及拉丁字符，未覆盖字形交由系统字体显示。字体和 [SIL OFL 1.1 许可](fonts/OFL-Newspaper-Serif.txt) 随静态站发布，只在使用报纸主题时加载字体。

- 新打开日报首页时，按北京时间显示当日已发布的期次。当天尚未出刊时，显示最近一期。单期页可用「上一期」「下一期」切换。
- 在侧栏点「全部日期」可按期次从新到旧浏览当前栏目，或查看全部内容。单栏目有固定地址，例如 `/daily/brain-cognition/`。日期已选中时，点栏目只筛选该期。侧栏栏目数字统计全库，按日期分组的卡片会显示栏目标签。
- 可按栏目、主题、搜索词或来源浏览。搜索匹配当前范围内的标题、来源、摘要和关键词等字段。点一个来源可查看相关内容，再点一次或按「清除」可取消筛选。切到缺少该来源的期次时会清除来源选择。
- 侧栏日期归档默认显示近 7 天的已发布期次。`show more` 展开近 3 个月，`show less` 收回。展开后点 `ALL` 可按月或按年浏览完整日历，选择绿色日期打开期次。登录后，日期颜色深浅反映该期的个人收藏数量。
- 卡片显示来源及发布或证据类型，原始发布日期仅在可核实时显示。桌面版右侧展示来源配图或发布方的媒体预览，移动版媒体位于卡片底部。「阅读原文」打开出处，播客的「收听本集」直达播放器。书籍与播客可用「用 ChatGPT 解读」打开预填的中文提示词，也可以手动复制提示词。论文卡片的同名入口会复制含原文链接的完整精读提示词，并在新标签页打开 ChatGPT。
- 浏览开放。点星标时如尚未登录，日报会提示使用 GitHub 登录，授权返回后自动收藏刚才选中的条目。同一账号登录后可在不同设备查看「精选」。旧的浏览器收藏可登录后从「精选」导入。账号入口在桌面侧栏和手机页眉。
- 同一浏览器在会话有效期内会自动恢复账号，包括关闭标签页或浏览器后再打开。手动退出会同步到其他日报标签页。服务端会话有效期为七天。

## 本地调试

```sh
git clone https://github.com/montaneh/martini-daily.git
cd martini-daily
python3 -m http.server 4173 --bind 127.0.0.1
```

打开 [本地日报](http://127.0.0.1:4173/)。完整归档页为 `archive.html`。修改页面、样式或脚本后刷新浏览器即可检查。本地预览可验证界面和筛选，真实 GitHub 登录与云端收藏在已发布域名调试。

## 数据维护

完整归档保存在 [SQLite 数据库](./storage/archive.sqlite3)。期次 JSON 包含 `issue` 和 `articles`，其中 `issue` 填写 `date` 和 `note`。有内容的期次按发布日期从早到晚自动编号，最早一期为 001。编辑已有期次时，先导出整期 JSON。

「离钳近」（Money Grip）不进入 SQLite 归档，也不改各日期刊或全站 RSS。每个工作日把一份 `columns/opportunities/YYYY-MM-DD.json` 放进仓库即可。文件名必须与其中的 `date` 相同。`items` 为当天商机，每条需要稳定的 `id`、`title` 和 `summary`；有来源时再写 `source`、`url`、`topic`、`evidence`、`tags`、`links`，以及 `whyClose`（为什么离钱近）和 `howToEnter`（怎么切入）。`whyClose` 与 `howToEnter` 可以是字符串，或由纯文本和 `{ "text", "url" }` 链接组成的列表。构建会生成 `/daily/opportunities/`、`/daily/opportunities/YYYY-MM-DD/` 和栏目 RSS/Atom。各栏目也可单独订阅，例如 `/daily/music-tech/rss.xml`。

```sh
python3 scripts/archive_store.py read-issue YYYY-MM-DD > issue.json
python3 scripts/archive_store.py upsert-issue issue.json
python3 scripts/archive_store.py export
```

首次录入新一期时，准备期次 JSON 后运行后两条命令。`upsert-issue` 会替换该期的完整条目列表。保留已有条目的 `id`，让读者的星标继续指向原条目。

- 文章记录 `issueDate`、`category`、`topic`、`source`、`sourceType`、`url`、`summary` 和关键词。原始发布日期 `publishedAt` 可省略或为 null。填写时使用可核实的 YYYY-MM-DD，不用期次或采集日代替。
- 资讯用一句话写清为什么值得看、读或听。普通条目填写 `whyRead`，书籍沿用 `book.whyRead`。指出具体的发现、论证、作品细节或可应用之处。原文入口直达核验过的首发页面、项目页或官方单集。
- 用 `evidence` 和 `peerReviewed` 记录证据类型。预印本明确标为「预印本」，并将 `peerReviewed` 设为 `false`。用 `supportingSource` 添加可核验的补充出处。同行评审论文及明确标注的预印本会显示论文解读入口，其他原始论文可用 `paper: true` 标记。
- 书籍用 `book` 记录作者、版本和 ISBN，播客用 `podcast` 记录主持人与嘉宾、时长和单集收听地址。
- 每期一个「每日书籍推荐」名额，占用当期 100 条上限中的一条。使用分类 `daily-books`，在 `book` 内填写 `workId`、`title`、`author`、`edition`、`publisher`、`genre`、`whyRead` 和 `startHere`。可填写 `isbn`、原作书名 `originalTitle` 与出版社试读 `preview`。同一作品跨译本和新版沿用 `workId`，并在选稿时查现有归档。旧期可继续按原栏目阅读既有书籍。
- 从 2026-12-10 起，每期在 `yoga-science` 栏目首位放一条 SomaFlow 练习，采用 `topic: "练习"` 和 `somaFlow: {"kind": "practice", "focus": "动作衔接"}`。练习方向也可填「呼吸」「身体觉察」「注意」「练习编排」。原创建议的 `publishedAt` 写练习首发日，`url` 链接到可核查的练习依据。引用同一来源的不同原创练习使用各自稳定的条目 ID，出版前仍按练习问题核对全库去重。新练习在 `somaFlow.reflection` 写一句练完后可以回答的观察问题，卡片及详情共用 Reflection。
- SomaFlow 市场观察有可核实的增量再收录。沿用 `yoga-science` 的「商业」，填 `somaFlow: {"kind": "market", "focus": "订阅课"}`，方向也可填「创作者会员」「体感交互」「设备」。两类均计入每期 100 条。写法和来源标准见 [SomaFlow 编辑约束](./SOURCES.md)。
- 没有获准使用的图片或官方嵌入时，设置 `"textOnly": true` 并省略整个 `image` 字段。保留原文、来源、解读和阅读理由，不加占位图。不确定首发日期时省略 `publishedAt`。
- 配图用 `image.src`、`alt`、`credit`、`page` 和 `license` 记录原图及使用条款。同一主题的资料照在署名中注明。发布方允许嵌入时可填写 `image.embed`。图表和书封使用 `display: "contain"` 保留完整画面。配图出处、署名和许可在资讯详情中展示。

开启 JavaScript 时，日报以 `data.js` 读取近期索引和最新一期。展开近三个月时读取 `data/three-months.js`。浏览全部日期或打开完整日历时使用 `data/archive.js`；往期正文从 `data/issues/` 按需加载。

## 发布

`montaneh/martini-daily` 保存 SQLite、前端模板和共用资源。`montaneh/montaneh.github.io` 通过 GitHub Actions 部署域名根目录，其中 `daily/` 是正式读者入口。

```sh
python3 scripts/archive_store.py export
python3 scripts/build_public_site.py --output /tmp/martini-daily-pages
python3 scripts/check_public_site.py --output /tmp/martini-daily-pages
```

生成器从一个 SQLite 快照导出 `/daily/` 的静态 HTML、浏览器数据、sitemap、RSS 和 Atom。首页和各栏目可在关闭 JavaScript 时按日期浏览，单期页保留整期摘要和原始出处。旧的 `/daily/categories/<栏目>/` 链接继续可访问，索引地址采用栏目短网址。点击资讯标题可查看摘要、推荐理由、来源与配图依据。「阅读原文」或对应类型的来源按钮直达首发出处。只有能补充一个不同于摘要和推荐理由的具体编辑判断时，才在 `data/editorial-notes.json` 按资讯 ID 加一段「马天尼速读」，填写 `lead`、可核验的 `sources` 和实际修订日 `updatedAt`。历史的分节解读仍由 `sections` 渲染。同行评审论文、预印本及标为论文的研究报告仍显示完整研究笔记。`research` 对象包含 `question`、`findings`、`limitations`、`implications` 和可核实的 `updatedAt`，早期论文可沿用 `data/research-notes.json`。归档的修改日期只在内容实际变动时写入。

每日荐读将通过核验的期次 JSON 提交到源仓库 `main` 的 `editions/YYYY-MM-DD.json`。优质且未重复的内容即使无法确认首发日也正常进入待确认稿。新条目须有 HTTPS 原文和来源类型。配图依次查原文、作者项目页或官网、对应论文 PDF，再搜索同一内容的图片。核对出处、署名和许可后直接展示。有可播放的官方视频时可用作配图。无合适素材时保留原文入口，由全站统一显示固定模糊图。SomaFlow 每日练习附 Reflection，其余内容附独立的推荐理由。论文附上 `research`；确有速读内容时才在同一提交更新 `data/editorial-notes.json`。 源仓库的 **Import reviewed editions** 将新增条目并入 SQLite、更新浏览器数据，通过构建和站内链接检查后才提交归档。重复运行会保留已经存入数据库的条目。所有栏目合计最多 100 条。补稿时先扣除已收录条数。合并后超过 100 条时，导入会报错并保留已发布内容。编辑已发布条目时，仍使用 `archive_store.py` 维护正式归档。

发布仓库的 **Publish Martini Daily to GitHub Pages** 在北京时间上午每半小时检查一次源仓库，下午及晚上继续补查。正式站与生成清单一致时跳过部署。有变化时将 HTML、期次索引、sitemap、RSS 和 Atom 同步上线，并验收线上期次链接。也可在 Actions 手动运行。发布失败时旧版继续可访问。生成清单之外的内容由发布仓库管理，包括原有域名首页、`robots.txt` 与 Search Console 验证文件。 [查看发布记录](https://github.com/montaneh/montaneh.github.io/actions/workflows/publish-daily.yml)

## 搜索与专题

[关键词配置](./seo-keywords.json) 记录品牌名称、搜索意图和目标页面。正式标志使用「马天尼DAILY」与 `MontaneDAILY`。带空格的「马天尼 DAILY」「Montane Daily」以及「马天尼日报」「马天尼日刊」均作为首页的品牌别称，Google 搜索不区分大小写。每日静态构建从同一份归档生成专题、文章详情、Sitemap、RSS、Atom 和不由浏览器额外加载的 `daily/data/article-seo.json`。文章 ID 保持稳定，专题引用同一篇正文。公开详情保留原网址，并随所含的独立解读或研究笔记进入 Sitemap。

专题的导读、精选和证据来源见 [专题配置](./data/seo-topics.json)。自动归类依据标题、标签和明确的主题提示，编辑也可指定关联。书籍专题自动汇集各栏目所有带 `book` 记录的条目，按收录日期展示，复用原有详情链接及收藏。书籍详情的「相关专题」链接回专题。记录实际修订日，避免每次构建刷新旧内容的时间。英文 About、专题和研究笔记只在有真实正文时发布。英文稿存于 [专题配置](./data/seo-topics.json) 和 [英文研究解读](./data/seo-english.json)，各语言页用自己的 Canonical 和双向 `hreflang`。

### 中英双语阅读

在侧栏、移动端顶部、归档或详情页点击 EN / 中文。默认显示中文，浏览器记住手动选择。可通过 `?lang=en` 和 `?lang=zh` 预览。已撰写的独立英文页优先，其余页面使用本地生成的英文阅读包，标明机器翻译。原文、媒体、登录与收藏 ID 不变。缺少译文时保留中文。阅读模式需要 JavaScript，不新增索引网址。进入单期只需公共词表和当期译文，跨期浏览、精选与搜索按所需日期加载。

`language.js` 保存界面译文，`data/en/` 按原文精确匹配。从 2026-12-19 起，云端采编每条内容时同步翻译。待确认稿须含中英文两版及来源覆盖报告。确认后将当期和专题译文与中文、解读一起提交。导入阶段只校验，缺译或校验失败时保留上一份完整归档。

原站提供音频时，备稿阶段核对节目名称、集号、嘉宾、版本和时长。保留原始落地页 `url` 和音频入口 `podcast.listenUrl`。优先将允许嵌入的官方单集播放器 HTTPS 地址写入 `podcast.audioEmbed`。仅当原站明确提供可公开播放的音频直链时，改填 `podcast.audioUrl`。非播客音频也可在条目顶层使用这两个字段，二选一。不要写入完整 iframe、临时签名、登录链接、视频、试听剪辑或节目列表。不要转存音频。未确认的保留原文入口。

音频与图、视频分开，音频独立显示在列表及详情页。若无图片和视频，沿用 `textOnly: true` 记录视觉部分。中英文均检查原站入口、可播放性和时长，标明视频版本差异。官方播放器支持范围见 `scripts/audio_players.py`。历史内容可按文章 ID 和原文地址在 `data/audio-players.json` 登记核实后的音频，不改交稿文件。运行 `python3 -B scripts/test_audio_players.py` 验证渲染。

在私有隔离工作副本导入中文稿和解读，并导出归档。以下命令中，`DAY` 是期次，`WORK` 是空的临时目录，`DRAFT` 是存有期次与解读的私稿目录。模型、临时词表和审校记录都留在仓库外。

```sh
python3 -B scripts/build_public_site.py --output "$WORK/pages"
python3 -B scripts/bilingual_draft.py missing "$WORK/pages/daily" "$DAY" --out "$WORK/new.json"
# 用已同步完成的译文填充 new.json 的每一项，补齐新增文本并复核
python3 -B scripts/bilingual_draft.py pack "$WORK/pages/daily" "$DAY" --translations "$WORK/new.json" --out "$DRAFT"
cp "$DRAFT/en-$DAY.json" "data/en/$DAY.json"
cp "$DRAFT/en-topics.json" data/en/topics.json
python3 -B scripts/build_public_site.py --output "$WORK/preview"
python3 -B scripts/check_public_site.py --output "$WORK/preview"
python3 -B scripts/bilingual_draft.py check "$WORK/preview/daily" "$DAY"
# 实际核对数字和单位、专名、证据条件及中英页面后再记入审校结果
python3 -B scripts/bilingual_draft.py review "$WORK/preview/daily" "$DAY" --out "$DRAFT" --reviewed numbers names scope pages
```

私稿中两份译文和 `en-review.json` 与期次、解读一起冻结。只有两份译文按上面的文件名映射进入公开目录。历史译文按相同中文原文复用。检查范围包括文章页、期次页、专题、关于页、图片说明和搜索字段。数字检查仅能发现部分问题，仍须逐篇对照原文和译文确认实验条件、准确度的分母及结论边界。

英文包与中文数据同一次提交，Pages 复核后在同一份发布包中更新界面脚本和两种语言的内容。预览需用 HTTP 同时提供构建目录的 `/daily/` 和源站的 `/martini-daily/`，直接打开本地 HTML 不能加载 JSON。

公开页面仍可用浏览器或扩展翻译为英文。官方英文页面及把页面语言更新为英文的翻译工具显示 **MontaneDAILY** 字标。仅字标保留正式拼写。英文标志沿用油画酒杯和草绿色。`Montane` 与原有 `DAILY` 使用同一套 Barlow Condensed ExtraBold Italic 字形，新增拉丁字体子集沿用 [SIL Open Font License](./fonts/OFL-Barlow.txt)。

在 [Google Search Console](https://search.google.com/search-console) 选择 URL 前缀资源 `https://montaneh.github.io/daily/`，在「站点地图」提交 `sitemap.xml`，再用「网址检查」测试首页、专题和英文样页。索引或效果数据以 Search Console 为准。 [Google 站点地图帮助](https://support.google.com/webmasters/answer/7451001) · [Google 网址检查帮助](https://support.google.com/webmasters/answer/9012289)

## 来源、统计与字标

日报优先收录学术期刊、研究机构、官方项目、博物馆、出版社和有专业采编能力的媒体。X、YouTube 与播客条目注明发布方，原文和配图条款随条目记录。 [编辑与来源说明](./SOURCES.md)

「马天尼」的三字字标采用自绘几何窄体，与 Barlow Condensed 800 Italic 的「DAILY」共用字高、基线和 7° 前倾角。两组字体随站点提供。 [中文字形源码](./fonts/build-han-wordmark.py) · [Barlow](https://github.com/jpt/barlow) · [字体许可证](./fonts/OFL-Barlow.txt)
