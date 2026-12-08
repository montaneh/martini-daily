# 马天尼DAILY

马天尼DAILY 是 Montane 策展的中文日报，关注新兴科技、脑认知科学、瑜伽、音乐科技与乐器、时尚与艺术品。新兴科技涵盖 AI、智能硬件和脑机接口，脑认知科学也推荐书籍，瑜伽兼顾科学、商业和哲学。

[阅读马天尼DAILY](https://montaneh.github.io/daily/) · [日期归档](https://montaneh.github.io/martini-daily/archive.html?from=daily) · [GitHub Pages 项目地址](https://montaneh.github.io/martini-daily/)

## 阅读与筛选

- 首页按北京时间打开当日已发布的一期。当天尚未出刊时打开最近一期，也可用「上一期」「下一期」切换。
- 可按栏目、主题、搜索词或「本期来源」浏览。搜索匹配本期条目的标题、来源、摘要和关键词等字段。点一个来源，右侧显示本期该来源的全部内容。再点一次或按「清除」可取消筛选。刷新后保留当前筛选，切到缺少该来源的期次时会清除来源选择。
- 侧栏日期归档默认显示近 7 天的已发布期次。`show more` 展开近 3 个月，`show less` 收回。展开后点 `ALL` 可按月或按年浏览完整日历，选择绿色日期打开期次。登录后，日期颜色深浅反映该期的个人收藏数量。
- 卡片显示来源、原始发布日期及发布或证据类型。桌面版右侧展示来源配图或发布方的媒体预览，移动版媒体位于卡片底部。「阅读原文」打开出处，播客的「收听本集」直达播放器。书籍与播客可用「用 ChatGPT 解读」打开预填的中文提示词，也可以手动复制提示词。
- 浏览开放。点星标时如尚未登录，日报会提示使用 GitHub 登录，授权返回后自动收藏刚才选中的条目。同一账号登录后可在不同设备查看「精选」。旧的浏览器收藏可登录后从「精选」导入。账号入口在桌面侧栏和手机页眉。

## 本地调试

```sh
git clone https://github.com/montaneh/martini-daily.git
cd martini-daily
python3 -m http.server 4173 --bind 127.0.0.1
```

打开 [本地日报](http://127.0.0.1:4173/)。完整归档页为 `archive.html`。修改页面、样式或脚本后刷新浏览器即可检查。本地预览可验证界面和筛选，真实 GitHub 登录与云端收藏在已发布域名调试。

## 数据维护

完整归档保存在 [SQLite 数据库](./storage/archive.sqlite3)。期次 JSON 包含 `issue` 和 `articles`，其中 `issue` 填写 `date`、`number` 和 `note`。从已有期次开始编辑时，先导出整期 JSON。

```sh
python3 scripts/archive_store.py read-issue YYYY-MM-DD > issue.json
python3 scripts/archive_store.py upsert-issue issue.json
python3 scripts/archive_store.py export
```

首次录入新一期时，准备期次 JSON 后运行后两条命令。`upsert-issue` 会替换该期的完整条目列表。保留已有条目的 `id`，让读者的星标继续指向原条目。

- 文章记录 `issueDate`、`category`、`topic`、`publishedAt`、`source`、`sourceType`、`url`、`summary` 和关键词。活动或播出日期可用 `dateLabel` 区分。
- 用 `evidence` 和 `peerReviewed` 记录证据类型。预印本明确标为「预印本」，并将 `peerReviewed` 设为 `false`。用 `supportingSource` 添加可核验的补充出处。
- 书籍用 `book` 记录作者、版本和 ISBN，播客用 `podcast` 记录主持人与嘉宾、时长和单集收听地址。
- 配图用 `image.src`、`alt`、`credit`、`page` 和 `license` 记录原图及使用条款。同一主题的资料照在署名中注明。发布方允许嵌入时可填写 `image.embed`。图表和书封使用 `display: "contain"` 保留完整画面。图片署名与来源同列。

首页以 `data.js` 读取近期索引和最新一期。展开近三个月时读取 `data/three-months.js`，打开完整日历时读取 `data/archive.js`。索引只含期次信息，往期正文从 `data/issues/` 按需加载。

## 发布

GitHub Pages 从 `main` 分支根目录发布。新一期由编辑选材、核验并入库，发布时一并提交 SQLite 数据库和导出的静态资源。

短网址 `/daily/` 由独立入口提供，与本站共用样式、脚本、配图及资讯数据。只更新期次数据时，短网址会随静态资源发布同步读到。改动首页 HTML 或资源版本引用后，也需同步短网址的入口文件。 [短网址入口仓库](https://github.com/montaneh/montaneh.github.io/tree/main/daily)

## 来源、统计与字标

日报优先收录学术期刊、研究机构、官方项目、博物馆、出版社和有专业采编能力的媒体。X、YouTube 与播客条目注明发布方，原文和配图条款随条目记录。 [编辑与来源说明](./SOURCES.md)

公开站点按匿名浏览会话估算访客与栏目访问量，并尊重浏览器隐私信号及先前的拒绝选择。新匿名访问的地理信息仅保留城市级估算，访问记录保留 30 天。本地预览的访问与线上报表分开。账号收藏与访问统计分别存储。

「马天尼」的三字字标采用自绘几何窄体，与 Barlow Condensed 800 Italic 的「DAILY」共用字高、基线和 7° 前倾角。两组字体随站点提供。 [中文字形源码](./fonts/build-han-wordmark.py) · [Barlow](https://github.com/jpt/barlow) · [字体许可证](./fonts/OFL-Barlow.txt)
