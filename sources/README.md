# 多渠道每日候选采集说明

本目录用于把 **SOURCES.md 持续来源**、**GrokBot / X 简报** 和 **GPT 每日推荐** 统一汇聚到同一个候选池，并在进入 `editions/YYYY-MM-DD.json` 之前完成预去重、栏目归类与 Schema 骨架生成。

## 目录约定

- `sources/registry.json`：由 `SOURCES.md` 自动生成的结构化来源清单（含 RSS/Atom 入口与栏目映射）。
- `sources/registry-proposals.json`：动态发现的新来源待审建议队列，确认后再合并回 `SOURCES.md`。
- `sources/x-briefs/YYYY-MM-DD.md`：每日 X 热点与商机简报（当前由 Cursor Agent 自动提交）。
- `sources/grok-briefs/YYYY-MM-DD.{json,md}`：独立 GrokBot 每日推荐投递目录（支持 JSON 或 Markdown 列表）。
- `sources/gpt-briefs/YYYY-MM-DD.{json,md}`：GPT 每日搜索推荐投递目录（支持 JSON 或 Markdown 列表）。
- `sources/inbox/YYYY-MM-DD.json`：三路汇聚并按 `storage/archive.sqlite3` 预去重后的当日候选池。

## 常用命令

```bash
# 1. 从 SOURCES.md 同步结构化来源清单
python3 -B scripts/sync_source_registry.py sync

# 2. 汇聚当日候选（离线模式，读取 x-briefs / grok-briefs / gpt-briefs）
python3 -B scripts/collect_candidates.py --date 2026-12-25

# 3. 汇聚当日候选并实时抓取 registry.json 中的 RSS/Atom 订阅源 + X 免登录 oEmbed 原帖核验
python3 -B scripts/collect_candidates.py --date 2026-12-25 --fetch-feeds --resolve-x

# 4. 记录动态发现的新来源到待审提案
python3 -B scripts/sync_source_registry.py propose \
  --name "新来源名称" \
  --url "https://example.com" \
  --category emerging-tech \
  --reason "持续发布一手硬件原型与实测"

# 5. 将已批准私稿中的 sources-pending.json（或提案队列）幂等合并写回 SOURCES.md
python3 -B scripts/sync_source_registry.py apply \
  --from /path/to/sources-pending.json \
  --date 2026-12-25
```

## GPT / GrokBot 投递格式

支持直接放入 Markdown（与 `x-briefs` 相同，`- **标题**：摘要 [原文](https://...)`），或放入结构化 JSON：

```json
{
  "items": [
    {
      "title": "条目标题",
      "summary": "一句话核心发现或推荐理由",
      "url": "https://example.com/article",
      "source": "发布方名称",
      "category": "emerging-tech",
      "publishedAt": "2026-12-25"
    }
  ]
}
```
