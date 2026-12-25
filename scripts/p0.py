import base64
from collections import Counter, defaultdict
import datetime
import datetime as dt
from datetime import date
import email.utils
from html.parser import HTMLParser
import hashlib
import json
from pathlib import Path
import re
import zlib
from zoneinfo import ZoneInfo


def need(ok):
    if not ok:
        raise ValueError("checkpoint conflict")


def unique(pairs):
    need(len(dict(pairs)) == len(pairs))
    return dict(pairs)


def encode(x):
    return json.dumps(
        x,
        ensure_ascii=False,
        sort_keys=True,
        allow_nan=False,
        separators=(",", ":"),
    ).encode()


def sha(b):
    return hashlib.sha256(b).hexdigest()


def measured(checks, attempt, send, *args, **kwargs):
    import time

    def now():
        return datetime.datetime.now(datetime.timezone.utc).isoformat(), time.monotonic_ns()

    require(not {"request", "checkedAt", "monoNs"}.intersection(attempt), "fresh attempt required")
    at, ns = now()
    attempt["request"] = dict(at=at, monoNs=ns)
    try:
        return send(*args, **kwargs)
    finally:
        attempt["checkedAt"], attempt["monoNs"] = now()
        checks.append(attempt)


def moment(t):
    require(isinstance(t, str) and t, "invalid time")
    x = datetime.datetime.fromisoformat(t.replace("Z", "+00:00"))
    need(x.tzinfo)
    return x


def valid(c, day):
    need(c["issueDate"] == day and re.fullmatch("[a-f0-9]{32}", c["traceId"]))
    a, b = c["start"], c["end"]
    need(type(a["monoNs"]) == type(b["monoNs"]) == int)
    s, e = moment(a["at"]), moment(b["at"])
    need(
        all(
            t.astimezone(datetime.timezone(datetime.timedelta(hours=8))).date().isoformat() == day
            for t in (s, e)
        )
    )
    need(
        s < e
        and 0 <= a["monoNs"] < b["monoNs"]
        and abs((e - s).total_seconds() - (b["monoNs"] - a["monoNs"]) / 1e9) <= 3
    )
    for z in c["anchors"]:
        need(type(z["monoNs"]) == int and re.fullmatch(r"[a-z0-9.-]+\.[a-z]{2,}", z["host"].lower()))
        t = moment(z["at"])
        need(z["phase"] in ("start", "end") and s <= t <= e and a["monoNs"] <= z["monoNs"] <= b["monoNs"])
        need(abs((t - s).total_seconds() - (z["monoNs"] - a["monoNs"]) / 1e9) <= 3)
        need(abs((t - (s if z["phase"] == "start" else e)).total_seconds()) <= 180)
        need(abs((email.utils.parsedate_to_datetime(z["date"]) - t).total_seconds()) <= 90)
        need(re.fullmatch("[a-f0-9]{64}", z["sha256"]))
    for phase in ("start", "end"):
        need(len({z["host"].lower() for z in c["anchors"] if z["phase"] == phase}) >= 2)


def cap(day):
    return (
        18
        if day == "2026-12-20"
        else 8
        if day == "2026-12-21"
        else 5
        if day == "2026-12-22"
        else 9
        if day >= "2026-12-23"
        else 7
    )


def restore(day, files):
    need(day >= "2026-12-20" and datetime.date.fromisoformat(day).isoformat() == day)
    state = dict(sources={}, items={}, rounds={}, extra={})
    chain = []
    for name, raw in sorted(files.items()):
        n = len(chain) + 1
        need(name == f"p0-{day}-{n:02}-{sha(raw)}.json" and n <= cap(day))
        x = json.loads(raw, object_pairs_hook=unique)
        c = x["clock"]
        valid(c, day)
        need(x["seq"] == n and x["prev"] == (chain[-1]["sha"] if chain else None))
        need(not chain or moment(chain[-1]["clock"]["end"]["at"]) < moment(c["start"]["at"]))
        need(all(y["clock"]["traceId"] != c["traceId"] for y in chain))
        need(re.fullmatch("[a-f0-9]{40}", x["base"]) and x["next"].strip())
        v = x["state"]
        for k in ("sources", "items", "rounds", "extra"):
            need(isinstance(v[k], dict))
        for k in ("sources", "items", "rounds"):
            need(state[k].keys() <= v[k].keys())
        for i, r in state["items"].items():
            need(v["items"][i]["ledger"]["firstDiscovery"] == r["ledger"]["firstDiscovery"])
        for i, r in v["items"].items():
            need(i == r["ledger"]["id"])
        state = v
        chain.append(dict(sha=sha(raw), clock=c, base=x["base"], todo=x["next"]))
    return state, chain


def save(day, files, clock, base, state, todo):
    _, chain = restore(day, files)
    valid(clock, day)
    state = json.loads(encode(state))
    clocks = [v["clock"] for v in chain] + [clock]
    repair_queue(state, clocks)
    audit_state(state, clocks, False)
    n = len(chain) + 1
    raw = encode(
        dict(
            seq=n,
            prev=chain[-1]["sha"] if chain else None,
            clock=clock,
            base=base,
            state=state,
            next=todo,
        )
    )
    name = f"p0-{day}-{n:02}-{sha(raw)}.json"
    restore(day, {**files, name: raw})
    return name, raw


def finish(day, files, clock):
    need(
        day < "2026-12-23"
        or len(files) <= 8
        or globals().get("_local_dec23", lambda *a: False)(day, files, clock)
    )
    _, chain = restore(day, files)
    valid(clock, day)
    need(chain and moment(chain[-1]["clock"]["end"]["at"]) < moment(clock["start"]["at"]))
    need(all(y["clock"]["traceId"] != clock["traceId"] for y in chain))
    return dict(
        issueDate=day,
        traceId=clock["traceId"],
        start=chain[0]["clock"]["start"],
        end=clock["end"],
        checkpoints=[y["sha"] for y in chain],
        final=clock,
    )


def pending(state, day=None):
    """Stable, per-source and per-candidate queues. Re-evaluate changed inputs."""
    out = {k: [] for k in ("sources", "rounds", "screen", "original", "media", "zh", "en")}
    for key in state["extra"].get("expectedSources", []):
        r = state["sources"].get(key, {})
        if not all(r.get(k) for k in ("checkedAt", "scan", "status", "evidence")) or r["status"] == "missed":
            out["sources"].append(key)
    for k in ("直查", "二轮", "查漏"):
        if state["rounds"].get(k, {}).get("completed") is not True:
            out["rounds"].append(k)
    for key, row in state["items"].items():
        ledger = row["ledger"]
        status = ledger.get("status")
        if status not in ("最终网站入选", "重复", "其他排除", "原文无法核验", "待核未完成"):
            out["screen"].append(key)
        if status != "最终网站入选":
            continue
        for step, field in [("original", "verifiedOriginal"), ("media", "media")]:
            if defect(ledger.get(field, {})):
                out[step].append(key)
            elif step == "media" and (row.get("article") or {}).get("issueDate", "") >= "2026-12-23":
                try:
                    check_media(row["article"], ledger[field])
                except (SystemExit, ValueError, TypeError, KeyError, AttributeError):
                    out[step].append(key)
        if not row.get("article") or not row.get("note"):
            out["zh"].append(key)
        elif not row.get("en") or row.get("reviewed") != sha(encode([row["article"], row["note"], row["en"]])):
            out["en"].append(key)
    start = state["rounds"].get("直查", {}).get("startedAt")
    if not day and start:
        day = moment(start).astimezone(datetime.timezone(datetime.timedelta(hours=8))).date().isoformat()
    if state["rounds"] and (not day or day >= "2026-12-23"):
        rows = [row["ledger"] for row in state["items"].values()]
        out["screen"] += [r["id"] for r in rows if r.get("status") == "待核未完成"]
        out["screen"] = list(dict.fromkeys(out["screen"] + tech_gaps(rows, signals_only=bool(out["rounds"]))))
        missing = tech_round_gaps(state["rounds"], rows)
        out["rounds"] = [k for k in ROUNDS if k in out["rounds"] or k in missing]
    return out


def screen_batches(state):
    groups = {}
    for uid in pending(state)["screen"]:
        row = state["items"][uid]["ledger"]
        u = row.get("url")
        groups.setdefault(u if isinstance(u, str) and u.strip() else (uid,), []).append(uid)
    seen = state["extra"].get("screenFacts") or {}
    from urllib.parse import urlsplit

    def spread(tier):
        hosts = {}
        for u, g in tier:
            try:
                h = urlsplit(u).hostname if isinstance(u, str) else None
            except ValueError:
                h = None
            hosts.setdefault(h, []).append(g)
        if sum(bool(h) for h in hosts) < 2:
            return [g for u, g in tier]
        out = []
        while hosts:
            for h in sorted(hosts, key=lambda h: -len(hosts[h]))[: 12 - len(out) % 12]:
                out.append(hosts[h].pop(0))
                if not hosts[h]:
                    del hosts[h]
        return out

    q = [[], []]
    for u, g in groups.items():
        q[all(i in seen for i in g)].append((u, g))
    rows = spread(q[0]) + spread(q[1])
    if state["rounds"].get("直查", {}).get("startedAt"):
        last = state["extra"].get("turns", {})

        def age(g):
            return min(
                (last.get(i, 0), moment(state["items"][i]["ledger"]["firstDiscovery"]["time"]), i)
                for i in g
            )

        old, new = [sorted((g for _, g in t), key=age) for t in q[::-1]]
        rows = []
        while old or new:
            part = old[:6] + new[:6]
            n = 12 - len(part)
            part += old[6 : 6 + n] + new[6 : 6 + n]
            old, new = old[6 + n :], new[6 + n :]
            rows += spread([(state["items"][g[0]]["ledger"].get("url"), g) for g in part])
    for i in range(0, len(rows), 12):
        yield rows[i : i + 12]


def touched(state, ids):
    ids = list(ids)
    need(len(ids) == len(set(ids)) and set(ids) <= state["items"].keys())
    turns = state["extra"].setdefault("turns", {})
    turns.update(dict.fromkeys(ids, 1 + max(turns.values(), default=0)))


def batch_get(urls, fetch, until):
    import time
    from urllib.parse import urlsplit
    from concurrent.futures import ThreadPoolExecutor

    groups = {}
    for u in dict.fromkeys(urls):
        p = urlsplit(u)
        need(p.scheme in ("https", "http") and p.hostname and p.username is None)
        groups.setdefault(p.hostname.rstrip("."), []).append(u)
    need(sum(map(len, groups.values())) <= 12)

    def worker(group):
        out = {}
        for u in group:
            seconds = min(10, until - time.monotonic())
            if seconds < 1:
                break
            a = {}
            try:
                status, data = measured([], a, fetch, u, seconds)
                a["status"] = int(status)
            except Exception as e:
                a["error"] = type(e).__name__
                out[u] = (a, None)
                break
            out[u] = (a, data)
            if a["status"] in (401, 403, 429, 503):
                break
        return out

    with ThreadPoolExecutor(6) as pool:
        return {k: v for r in pool.map(worker, groups.values()) for k, v in r.items()}


def seal(day, files, clock, state, articles, notes):
    need(state["extra"].get("expectedSources") and not any(pending(state, day).values()))
    need(not state["extra"].get("blocked"))
    if day >= "2026-12-23":
        need(all(x["ledger"]["status"] != "待核未完成" for x in state["items"].values()))
    prev, _ = restore(day, files)
    for k in ("items", "sources", "rounds"):
        need(prev[k].keys() <= state[k].keys())
    for i, r in prev["items"].items():
        need(state["items"][i]["ledger"]["firstDiscovery"] == r["ledger"]["firstDiscovery"])
    items = state["items"]
    ids = [a["id"] for a in articles]
    need(0 < len(ids) <= 100 and len(ids) == len(set(ids)))
    need(set(ids) == set(notes) == {k for k, v in items.items() if v["ledger"]["status"] == "最终网站入选"})
    for a in articles:
        i = a["id"]
        need(a == items[i]["article"] and notes[i] == items[i]["note"])
    log = finish(day, files, clock)
    audit_state(state, [v["clock"] for v in restore(day, files)[1]] + [clock], True)
    return log


def require(ok, message):
    if not ok:
        raise ValueError(message)


def locate(t, clocks):
    instant = moment(t)
    found = [c for c in clocks if moment(c["start"]["at"]) <= instant <= moment(c["end"]["at"])]
    require(len(found) == 1, "time outside a single measured segment")
    return found[0]


def point(obj, key, clock):
    n = obj["monoNs"]
    require(type(n) is int and n > 0, "invalid monoNs")
    t = moment(obj[key])
    if clock:
        a, b = clock["start"], clock["end"]
        require(
            moment(a["at"]) <= t <= moment(b["at"]) and a["monoNs"] <= n <= b["monoNs"],
            "cross-segment measurement",
        )
        require(abs((t - moment(a["at"])).total_seconds() - (n - a["monoNs"]) / 1e9) <= 3, "clock drift")
    return t


def evidence(record, clocks=None):
    window = locate(record["checkedAt"], clocks) if clocks else None
    point(record, "checkedAt", window)
    checks = record.get("checks")
    require(isinstance(checks, list) and (checks or record.get("textOnly") is True), "missing checks")
    for i, attempt in enumerate(checks):
        require(isinstance(attempt, dict), "invalid check")
        req = attempt.get("request")
        require(
            isinstance(req, dict) and {"at", "monoNs"} <= req.keys(),
            f"checks[{i}] missing request.at / request.monoNs",
        )
        start = point(req, "at", window)
        end = point(attempt, "checkedAt", window)
        require(start <= end and req["monoNs"] <= attempt["monoNs"], f"checks[{i}] reversed time")
        if "at" in attempt and window:
            require(locate(attempt["at"], [window]) == window, "invalid request segment")


def defect(record, clocks=None):
    try:
        evidence(record, clocks)
    except (KeyError, TypeError, ValueError, AttributeError, OverflowError) as e:
        return str(e)[:120] or "invalid measurement"


def repair_queue(state, clocks):
    extra = state["extra"]
    todo = []
    for key, row in state["items"].items():
        ledger = row["ledger"]
        for field in ("verifiedOriginal", "media"):
            record = ledger.get(field)
            if record is None or ledger.get("status") != "最终网站入选":
                continue
            error = defect(record, clocks)
            if error:
                extra.setdefault("rejectedEvidence", []).append(
                    dict(id=key, field=field, reason=error, record=ledger.pop(field))
                )
                todo.append((key, field, error))
    for key, r in state["sources"].items():
        if "checkedAt" not in r:
            continue
        try:
            point(r, "checkedAt", locate(r["checkedAt"], clocks))
        except (ValueError, TypeError, KeyError, AttributeError, OverflowError) as e:
            extra.setdefault("rejectedEvidence", []).append(
                dict(source=key, record=r.copy(), reason=str(e)[:120])
            )
            r.pop("checkedAt")
            todo.append((key, "source", str(e)[:120]))
    return todo


def audit_state(state, clocks, final):
    for k, r in state["sources"].items():
        if final or "checkedAt" in r:
            point(r, "checkedAt", locate(r["checkedAt"], clocks))
        if final:
            require(r.get("status") in ("updated", "unchanged", "blocked", "curated"), "unresolved source " + k)
    for name, r in state["rounds"].items():
        for k in ("startedAt", "endedAt"):
            if final or r.get(k):
                locate(r[k], clocks)
        for q in r.get("检索", []):
            locate(q["at"], clocks)
    for k, row in state["items"].items():
        entry = row["ledger"]
        require(k == entry["id"], "ledger ID")
        locate(entry["firstDiscovery"]["time"], clocks)
        for field in ("verifiedOriginal", "media"):
            r = entry.get(field) or {}
            if entry.get("status") == "最终网站入选" and (final or r.get("checkedAt")):
                why = defect(r, clocks)
                require(not why, f"{k} {field} {why}")
        if final and entry["status"] == "最终网站入选":
            media = entry["media"]
            if row["article"].get("textOnly") is True:
                require(
                    media.get("textOnly") is True and str(media.get("basis") or "").strip(),
                    "missing text-only rationale " + k,
                )
            else:
                require(media.get("textOnly") is not True, "media mismatch " + k)


def read(raw):
    return json.loads(raw, object_pairs_hook=unique)


def decode_package(day, raw):
    require(0 < len(raw) <= 768 * 1024**2, "handoff size")
    values = read(raw)
    require(isinstance(values, dict), "file map")
    data = {}
    for name, value in values.items():
        require(re.fullmatch(r"(?:draft-assets/)?[a-zA-Z0-9][a-zA-Z0-9_.-]*", name) and isinstance(value, str), "path")
        data[name] = base64.b64decode(value, validate=True) if name.startswith("draft-assets/") else value.encode()
    require(sum(map(len, data.values())) <= 512 * 1024**2, "unpacked size")
    m = read(data.pop("manifest.json"))
    require(not {"jsonSha256", "zipSha256"}.intersection(m) and "received.json" not in data, "reserved")
    require(m["issueDate"] == day and re.fullmatch("[0-9a-f]{40}", m["baseCommit"]), "day/base")
    claims = {k: sha(v) for k, v in data.items()}
    require(claims == m["claimHashes"] and sha(json.dumps(claims, sort_keys=True).encode()) == m["version"], "manifest")
    edition, notes = check_claims(m, data.__getitem__)
    require(0 < len(set(m["ids"])) == len(m["ids"]) == m["siteCount"] == len(notes) == m["newCount"] <= 100, "counts")
    require(read(data["media-manifest.json"]) == media_manifest(edition["articles"]), "media")
    read(data["sources-pending.json"])
    log, audit, coverage = [read(data[n + ".json"]) for n in ("clock", "audit", "source-coverage")]
    require(all(x["issueDate"] == day and x["traceId"] == log["traceId"] for x in (audit, coverage)), "trace")
    validate_rounds(audit, log, m["ids"])
    return m, data, log, audit, coverage, edition, notes


def preflight(day, files, raw, doc, state):
    m, data, log, audit, coverage, edition, notes = decode_package(day, raw)
    if day >= "2026-12-25":
        require("segment-evidence.json" in data, "missing checkpoint evidence")
        seg_evidence = read(data["segment-evidence.json"])
        require(isinstance(seg_evidence, list) and len(seg_evidence) == len(files), "checkpoint evidence count")
        used = set()
        for row, (name, content) in zip(seg_evidence, sorted(files.items()), strict=True):
            clock = read(content)["clock"]
            require(all(row.get(k) == clock[k] for k in ("traceId", "start", "end")), "checkpoint evidence clock " + name)
            drive, run = row["drive"], row["run"]
            require(
                drive["name"] == name
                and bool(re.fullmatch("[a-zA-Z0-9_-]+", drive["id"]))
                and drive["sha256"] == row["readbackSha256"] == sha(content)
                and drive["bytes"] == len(content),
                "checkpoint evidence Drive " + name,
            )
            require(
                bool(re.fullmatch("[a-zA-Z0-9_-]{8,128}", run["id"]))
                and run["id"] not in used
                and run["recorded_status"] in ("completed", "failed"),
                "checkpoint original run " + name,
            )
            start, end = moment(clock["start"]["at"]), moment(clock["end"]["at"])
            scheduled, platform, done = map(moment, (run["scheduled_for"], run["started_at"], run["completed_at"]))
            created = moment(drive["createdAt"])
            grace = datetime.timedelta(seconds=3)
            require(
                scheduled - datetime.timedelta(minutes=5) <= start
                and platform - grace <= end <= created + grace
                and created <= done + grace
                and end <= done + grace,
                "checkpoint run timing " + name,
            )
            used.add(run["id"])
    require(log == seal(day, files, log["final"], state, edition["articles"], notes), "seal mismatch")
    require({r["id"]: r for r in audit["逐条账本"]} == {k: r["ledger"] for k, r in state["items"].items()}, "ledger export")
    require(audit["各轮"] == state["rounds"], "rounds export")
    require(sorted(map(encode, coverage["sources"])) == sorted(map(encode, state["sources"].values())), "source export")
    require(audit.get("historicalErrata", []) == state["extra"].get("historicalErrata", []), "errata export")
    validate_sources(coverage, m, doc)
    clocks = [r["clock"] for r in restore(day, files)[1]] + [log["final"]]
    windows = [(moment(c["start"]["at"]), moment(c["end"]["at"]), lambda x, k, c=c: point(x, k, c)) for c in clocks]
    lineage(files, windows, audit, coverage, clocks)
    return sha(raw), len(raw), m["version"]


def readback(name, raw, download, meta, folder, owner_id):
    require(
        owner_id
        and owner(folder, "application/vnd.google-apps.folder") == owner_id
        and owner(meta, "application/json") == owner_id
        and folder["id"] == "1LyLazFsEsnoZ_bOoNthE--FNlxjFHip9",
        "private owner",
    )
    require(
        meta["parent_ids"] == [folder["id"]]
        and meta["title"] == name
        and re.fullmatch("[a-zA-Z0-9_-]+", meta["id"])
        and int(meta["size"]) == len(raw) > 0
        and meta["sha256_checksum"] == sha(raw)
        and isinstance(download, bytes)
        and download == raw,
        "readback failed",
    )
    return sha(download)


def ready(day, files, raw, doc, state, download, meta, folder, owner_id):
    digest, length, version = preflight(day, files, raw, doc, state)
    require(readback("daily-" + day + ".json", raw, download, meta, folder, owner_id) == digest, "different bytes")
    return dict(
        sha256=digest,
        bytes=length,
        version=version,
        driveFileId=meta["id"],
        traceId=read(read(raw)["clock.json"])["traceId"],
    )


def by_time(event, windows):
    t = stamp(event)
    found = [i for i, (lo, hi, _) in enumerate(windows) if lo <= t <= hi]
    require(len(found) == 1, "证据不属于唯一实测段 " + event)
    return found[0]


def lineage(files, windows, audit, coverage, clocks):
    states = [read(raw)["state"] for _, raw in sorted(files.items())]
    for r in coverage["sources"]:
        i = by_time(r["checkedAt"], windows)
        windows[i][2](r, "checkedAt")
    seen = set()
    for i, state in enumerate(states):
        for row in state["items"].values():
            first = row["ledger"]["firstDiscovery"]
            require(by_time(first["time"], windows) <= i, "提前登记候选")
        seen.update(state["items"])
    entries = {x["id"]: x for x in audit["逐条账本"]}
    require(seen <= entries.keys(), "断点候选未全部入账")
    source_keys = lambda row: (row["name"], row["entry"])
    final_sources = {source_keys(x) for x in coverage["sources"]}
    for state in states:
        require(all(source_keys(r) in final_sources for r in state["sources"].values()), "断点来源丢失")

    def check_point(obj, key="at"):
        i = by_time(obj[key], windows)
        return windows[i][2](obj, key)

    for row in coverage["sources"]:
        i = by_time(row["checkedAt"], windows)
        if i < len(states):
            require(
                any(
                    all(row.get(k) == v for k, v in src.items() if k not in ("refs", "candidates"))
                    and source_keys(src) == source_keys(row)
                    and src["checkedAt"] == row["checkedAt"]
                    and src["monoNs"] == row["monoNs"]
                    and src["status"] == row["status"]
                    and src["evidence"] == row["evidence"]
                    and src["scan"] == row["scan"]
                    for src in states[i]["sources"].values()
                ),
                "来源证据和断点不符",
            )
    for name, r in audit["各轮"].items():
        by_time(r["startedAt"], windows)
        by_time(r["endedAt"], windows)
        for query in r["检索"]:
            i = by_time(query["at"], windows)
            if i < len(states):
                require(query in states[i]["rounds"][name]["检索"], "检索证据和断点不符")
    for uid, row in entries.items():
        first = row["firstDiscovery"]
        i = by_time(first["time"], windows)
        if i < len(states):
            require(states[i]["items"][uid]["ledger"]["firstDiscovery"] == first, "候选发现依据改变")
        for key in ("verifiedOriginal", "media"):
            if not (row.get(key) or {}).get("checkedAt"):
                require(row.get("status") != "最终网站入选", f"{uid} {key} missing completion")
                continue
            i = by_time(row[key]["checkedAt"], windows)
            check_point(row[key], "checkedAt")
            if row.get("status") == "最终网站入选":
                why = defect(row[key], clocks)
                require(not why, f"{uid} {key} {why}")
            if i < len(states):
                require(states[i]["items"][uid]["ledger"][key] == row[key], "原文或媒体证据改变")
            for check in row[key].get("checks", []):
                for field in ("at", "checkedAt"):
                    if field in check:
                        require(by_time(check[field], windows) == i, "请求跨段")
                if "request" in check:
                    require(by_time(check["request"]["at"], windows) == i, "请求起止跨段")
    return windows, check_point


stamp = moment
parse = read
check = lambda x: require(x, "owner")


def owner(meta, mime):
    check(
        isinstance(meta, dict)
        and meta["mime_type"] == mime
        and meta["shared"] is False
        and meta["drive_id"] is None
        and meta.get("source_visibility_status") != "access_not_verified"
        and not meta.get("shortcut_target_id")
        and not meta.get("trashed")
        and not meta.get("has_augmented_permissions")
    )
    permissions = meta["permissions"]
    check(isinstance(permissions, list) and len(permissions) == 1)
    user = permissions[0]
    check(
        isinstance(user, dict)
        and user["type"] == "user"
        and user["role"] == "owner"
        and not user.get("deleted")
        and not user.get("allowFileDiscovery")
    )
    email_addr = user.get("emailAddress")
    check(email_addr is None or isinstance(email_addr, str) and email_addr.strip())
    return email_addr.casefold() if email_addr else None


def is_link_only_media(im):
    return isinstance(im, dict) and im.get("display") == "link"


def media_manifest(articles):
    """A text-only decision is explicit and cannot carry an unlicensed visual."""
    result = []
    for a in articles:
        if a.get("textOnly") is True:
            require(a.get("issueDate", "") < "2026-12-23", "入选稿须附图或视频")
            require("image" not in a, "纯文字稿不得附带图片或嵌入")
            result.append(dict(id=a["id"], textOnly=True))
        else:
            im = a.get("image")
            require(
                isinstance(im, dict) and "id" not in im and "textOnly" not in im,
                "图片或视频缺失或格式错误",
            )
            if is_link_only_media(im):
                require(
                    bool(im.get("page")) and not (im.get("src") and im.get("embed")),
                    "原站链接媒体格式错误",
                )
            else:
                require(bool(im.get("src")) != bool(im.get("embed")), "图片或视频缺失或格式错误")
            result.append(dict(id=a["id"], **im))
    return result


START = "2026-12-19"


def packs(day):
    """Private filename to public Git path. The review never goes to Git."""
    return {f"en-{key}.json": f"data/en/{key}.json" for key in (day, "topics")}


def check_media(article, media):
    uid = article["id"]
    im = article.get("image")

    def url(v):
        return isinstance(v, str) and re.fullmatch(r"https://[^/\s]+/\S+", v)

    link_only = is_link_only_media(im)
    if link_only:
        require(
            not article.get("textOnly")
            and not (im.get("src") and im.get("embed"))
            and url(im.get("page"))
            and (not im.get("embed") or url(im.get("embed")))
            and (not im.get("src") or url(im.get("src")))
            and all(isinstance(im.get(k), str) and im[k].strip() for k in ("alt", "credit", "page", "license")),
            "原站链接媒体署名或地址缺失 " + uid,
        )
    else:
        require(
            not article.get("textOnly")
            and isinstance(im, dict)
            and bool(im.get("src")) != bool(im.get("embed"))
            and url(im.get("src") or im.get("embed"))
            and all(isinstance(im.get(k), str) and im[k].strip() for k in ("alt", "credit", "page", "license")),
            "缺原图或视频及署名 " + uid,
        )
    original = media.get("sourceAudio")
    episode = article.get("podcast", article)
    podcast = "podcast" in article or re.match(r"播客|podcast\b", article.get("sourceType", ""), re.I)
    require(
        type(original) is bool
        and isinstance(episode, dict)
        and (not podcast or original and "podcast" in article),
        "原始音频标记缺失或不符 " + uid,
    )
    parts = episode.get("audioSegments")
    audio = [episode[k] for k in ("audioUrl", "audioEmbed", "audioSegments") if k in episode]
    if link_only and not podcast:
        require(not audio, "受保护音乐仅保留原站链接，禁止嵌入或播放音频 " + uid)
    else:
        require(
            len(audio) == int(original)
            and (
                not audio
                or (
                    isinstance(parts, list) and len(parts) > 1 and all(url(p["url"]) for p in parts)
                    if parts is not None
                    else url(audio[0])
                )
            ),
            "缺原始音频或播放器冲突 " + uid,
        )


def check_claims(m, read_fn):
    """read_fn is the archive's bytes lookup or a frozen directory's read function."""
    day = m["issueDate"]
    if day < START:
        return
    require(dt.date.fromisoformat(day).isoformat() == day, "双语稿日期异常")
    claims = m["claimHashes"]
    require(sha(json.dumps(claims, sort_keys=True).encode()) == m["version"], "双语稿版本不符")
    names = [f"edition-{day}.json", f"notes-{day}.json", *packs(day)]
    values = {}
    for name in [*names, "en-review.json"]:
        require(name in claims, "双语稿缺少冻结文件 " + name)
        raw = read_fn(name)
        require(sha(raw) == claims[name], "双语稿文件摘要不符 " + name)
        values[name] = parse(raw)
    review = values["en-review.json"]
    require(
        isinstance(review, dict) and review.get("issueDate") == day and review.get("ids") == m["ids"],
        "英译复核期次或条目顺序不符",
    )
    require(review.get("sha256") == {k: claims[k] for k in names}, "英译复核未绑定中英文原件")
    checks = review.get("checks")
    require(
        isinstance(checks, dict) and all(checks.get(k) is True for k in ("numbers", "names", "scope", "pages")),
        "英译数字、专名、证据范围或页面未通过复核",
    )
    for name in packs(day):
        pack_data = values[name]
        require(
            isinstance(pack_data, dict)
            and pack_data
            and all(isinstance(v, str) and k.strip() and v.strip() for k, v in pack_data.items()),
            "英译包须为非空的字符串映射 " + name,
        )
    edition, notes = (values[n] for n in names[:2])
    require(
        edition["issue"]["date"] == day
        and [x["id"] for x in edition["articles"]] == m["ids"]
        and all(x["issueDate"] == day for x in edition["articles"]),
        "双语稿中文原件与清单不符",
    )
    require(isinstance(notes, dict) and set(notes) == set(m["ids"]), "双语稿缺当期解读")
    if day >= "2026-12-23":
        raw = read_fn("audit.json")
        require(sha(raw) == claims["audit.json"], "媒体账本不符")
        ledger = {r["id"]: r for r in parse(raw)["逐条账本"]}
        for item in edition["articles"]:
            check_media(item, ledger[item["id"]]["media"])
    rows = edition.get("montaneRead", [])
    require(
        isinstance(rows, list) and (not rows or any(a["category"] == "daily-books" for a in edition["articles"])),
        "书摘必须归属当期每日书籍推荐",
    )
    for row in rows:
        require(
            isinstance(row, dict)
            and {"author", "title", "quote"} <= row.keys() <= {"author", "title", "quote", "mark"}
            and all(
                isinstance(v, str)
                and v.strip()
                and not re.search(r"(?i)readwise|gmail|@|://|www\.|<|>|[\x00-\x1f]|unsubscribe|mailto:", v)
                for v in row.values()
            )
            and row.get("mark", "") in row["quote"],
            "书摘字段或隐私审核失败",
        )
    return edition, notes


ROUNDS = ("直查", "二轮", "查漏")


def tech_key(s):
    import unicodedata

    return " ".join(unicodedata.normalize("NFKC", s or "").casefold().split())


def weak_claim(x):
    return re.search(
        r"独立.{0,6}(性能|验证|测评|评测|实测|基准|对照|复现)|成本对照|节省.{0,4}(时间|成本)|(?:无法|难以).{0,3}归因|independent (?:review|benchmark|test|evaluation|validation)",
        x.get("reason") or "",
        re.I,
    )


def tech_reason(x):
    reason = (x.get("reason") or "").strip()
    return bool(reason and reason != x.get("techSkip") and not weak_claim(x))


def tech_round_gaps(rounds, rows):
    by_id = {r["id"]: r for r in rows}
    gaps = {}
    seen = set()
    first = set()
    direct = set()
    for n, k in enumerate(ROUNDS):
        ids = set()
        terms = set()
        sources = set()
        fresh = set()
        for q in rounds.get(k, {}).get("检索", []):
            if "techIds" not in q:
                continue
            hits = q["techIds"]
            if not (
                isinstance(hits, list)
                and all(
                    isinstance(i, str)
                    and i in by_id
                    and by_id[i].get("firstDiscovery", {}).get("round", k) in ROUNDS[: n + 1]
                    for i in hits
                )
                and len(set(hits)) == len(hits)
                and all(isinstance(q.get(j), str) and q[j].strip() for j in ("query", "source", "at", "result"))
            ):
                gaps[k] = "科技检索记录或候选编号无效"
                continue
            ids.update(hits)
            term, source = tech_key(q["query"]), tech_key(q["source"])
            if term not in seen and (n != 1 or source not in direct):
                fresh.update(hits)
            terms.add(term)
            sources.add(source)
        if not terms - seen:
            gaps[k] = "缺独立科技检索"
        seen.update(terms)
        covered = {tech_key(by_id[i].get("techEvent")) for i in fresh} - {""}
        unlinked = {
            i
            for i, x in by_id.items()
            if x.get("techMain") is True
            and x.get("firstDiscovery", {}).get("round") == k
            and tech_key(x.get("techEvent")) not in covered
        }
        if unlinked:
            gaps[k] = "缺首次发现的事件依据 " + ",".join(sorted(unlinked))
        if n == 0:
            first = ids
            direct = sources
        elif n == 1:
            if not sources - direct:
                gaps[k] = "需换来源交叉检索"
            missed = {
                i
                for i in first - fresh
                if tech_key(by_id[i].get("techEvent")) not in covered
                and (by_id[i].get("techEvent") or by_id[i].get("techSkip") != "非热点")
            }
            if missed:
                gaps[k] = "未追查首轮线索 " + ",".join(sorted(missed))
        else:
            missed = {i for i, x in by_id.items() if x.get("techMain") is True and i not in fresh}
            if missed:
                gaps[k] = "未核对主新闻 " + ",".join(sorted(missed))
        for i in sorted(ids):
            x = by_id[i]
            if not tech_key(x.get("techEvent")) and not (x.get("techSkip") == "非热点" and tech_reason(x)):
                gaps[k] = "未归组或说明误报 " + i
    return gaps


def tech_gaps(rows, signals_only=False):
    groups = {}
    gap = []
    total = 0
    for x in rows:
        total += x.get("status") == "最终网站入选"
        name = tech_key(x.get("techEvent"))
        if name:
            groups.setdefault(name, []).append(x)
        elif x.get("techMain") is True:
            gap.append(x["id"])
        elif (
            x.get("status") in ("其他排除", "原文无法核验", "重复", "最终网站入选")
            and not (x.get("techSkip") == "非热点" and tech_reason(x))
            and (
                re.search(
                    r"^\s*introducing\b|\b(launches|unveils|rolls out|now available|early access|limited preview|open weights)\b|(?<!当)(?<!作)首发(?!日|时间)|(?:首次|正式|限量|限时|小范围|分批|全面|扩大|首批|逐步|向.{1,8})开放|开放(?:测试|申请|访问|预览|权重)|正式发布|(?:发布|推出|开源)新?(?:模型|芯片|一代|机器人)|重大突破",
                    (x.get("title") or "") + " " + str(x.get("basis") or ""),
                    re.I,
                )
                or x.get("status") in ("其他排除", "原文无法核验")
                and weak_claim(x)
            )
        ):
            gap.append(x["id"])
    if signals_only:
        return gap
    for group in groups.values():
        mains = [x for x in group if x.get("techMain") is True]
        if len(mains) == 1:
            x = mains[0]
            skip, status = x.get("techSkip"), x.get("status")
            if status == "最终网站入选" and not skip:
                continue
            if tech_reason(x) and (
                status == "重复"
                and skip == "重复"
                or status in ("原文无法核验", "其他排除")
                and skip == "发布未核实"
                or status == "其他排除"
                and (skip in ("无实质新增", "缺合规媒体") or skip == "名额已满" and total == 100)
            ):
                continue
        gap.extend(x["id"] for x in group)
    return gap


def check_decisions(rows, day, end):
    if day < "2026-12-22":
        return
    if day >= "2026-12-23":
        gaps = tech_gaps(rows)
        require(not gaps, "查漏复核科技热点 " + ",".join(gaps))
    from urllib.parse import urlsplit

    for x in rows:
        if x["status"] != "待核未完成":
            require(x["status"] in ("最终网站入选", "重复", "其他排除", "原文无法核验"), "候选未完成 " + x["id"])
            continue
        require(day < "2026-12-23", "本期须逐条完成判定")
        require(stamp(end) >= stamp(day + "T08:55:00+08:00"), "未到末轮")
        require(
            all(isinstance(x.get(k), str) and x[k].strip() for k in ("title", "url", "basis", "reason", "nextStep")),
            "顺延资料不全 " + x["id"],
        )
        u = urlsplit(x["url"])
        require(u.scheme in ("http", "https") and u.hostname and u.username is None, "顺延原文地址无效 " + x["id"])


def validate_rounds(a, clock, ids):
    entries = a["逐条账本"]
    require(isinstance(entries, list) and len({x["id"] for x in entries}) == len(entries), "候选重复记账")
    require(
        set(a["各轮"]) == set(ROUNDS) and all(x["firstDiscovery"]["round"] in ROUNDS for x in entries),
        "三轮缺失或归属错误",
    )
    require({x["id"] for x in entries if x["status"] == "最终网站入选"} == set(ids), "入选与当期稿件不一致")
    check_decisions(entries, a["issueDate"], clock["end"]["at"])
    if a["issueDate"] >= "2026-12-23":
        missing = tech_round_gaps(a["各轮"], entries)
        require(not missing, "科技热点检索缺口 " + str(missing))
    if "2026-12-19" <= a["issueDate"] < "2026-12-23":
        require(not any(x["status"] == "缺配图或获准媒体" for x in entries), "不得单因缺图淘汰")
    previous = stamp(clock["start"]["at"])
    seen = set()
    summary = {}
    for name in ROUNDS:
        r = a["各轮"][name]
        require(r.get("completed") is True, name + "未完成")
        start, end = stamp(r["startedAt"]), stamp(r["endedAt"])
        require(previous <= start < end <= stamp(clock["end"]["at"]), name + "执行顺序或时间异常")
        previous = end
        if name == "查漏":
            require(isinstance(r.get("缺口"), str) and r["缺口"].strip(), "缺少查漏说明")
        keys = set()
        require(isinstance(r["检索"], list) and r["检索"], name + "无检索记录")
        for item in r["检索"]:
            require(
                all(isinstance(item.get(k), str) and item[k].strip() for k in ("query", "source", "at", "result")),
                name + "缺检索证据",
            )
            require(start <= stamp(item["at"]) <= end, name + "检索时间越界")
            keys.add(tuple(" ".join(item[k].casefold().split()) for k in ("query", "source")))
        require(keys - seen, name + "完全重复之前的检索")
        seen.update(keys)
        cohort = [x for x in entries if x["firstDiscovery"]["round"] == name]
        expected = {
            "候选": len(cohort),
            "重复": sum(x["status"] == "重复" for x in cohort),
            "最终网站入选": sum(x["status"] == "最终网站入选" for x in cohort),
        }
        require(
            all(type(r["漏斗"].get(k)) is int and r["漏斗"][k] == v for k, v in expected.items()),
            name + "漏斗与账本不符",
        )
        summary[name] = expected
    return summary


CHANNELS = ("X", "LinkedIn", "YouTube", "Google Scholar", "Gmail", "Grok", "夹缝日报")
QUALITY = json.loads(
    zlib.decompress(
        base64.b64decode(
            b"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"
        )
    )
)


def links(doc):
    return list(dict.fromkeys(re.findall(r"\]\((https?://[^)]+)\)", doc)))


def validate_sources(report, manifest, doc):
    for key in ("baseCommit", "issueDate"):
        require(report[key] == manifest[key], "覆盖报告期次或提交不符")
    rows = report["sources"]
    urls = links(doc)
    quality_seen = set()
    refs = []
    counts = Counter()
    require(isinstance(rows, list) and rows and links(doc), "来源清单为空")
    for row in rows:
        require(all(isinstance(row[k], str) and row[k].strip() for k in ("name", "entry", "evidence")), "缺来源或核验证据")
        t = dt.datetime.fromisoformat(row["checkedAt"].replace("Z", "+00:00"))
        require(
            t.tzinfo and t.astimezone(ZoneInfo("Asia/Shanghai")).date().isoformat() == manifest["issueDate"],
            "非当日核验",
        )
        require(row["status"] in ("updated", "unchanged", "blocked", "curated"), "漏查或状态异常")
        require(
            isinstance(row["candidates"], list)
            and isinstance(row["refs"], list)
            and all(type(i) == int for i in row["refs"]),
            "编号或候选格式错误",
        )
        if manifest["issueDate"] >= "2026-12-19":
            scope = row.get("scan") or {}
            require(
                all(isinstance(scope.get(k), str) and scope[k].strip() for k in ("range", "stop", "gaps")),
                "需记录浏览范围、停止依据与缺口 " + row["name"],
            )
            count = scope.get("seen")
            require(count is None or (type(count) == int and count >= 0), "浏览量须为实测整数或空值")
            if row["status"] != "blocked" and (count is None or count <= 2):
                require(bool(str(scope.get("followUp") or "").strip()), "浅查需补检或解释 " + row["name"])
        if row["status"] == "curated":
            owned = {urls[i - 1] for i in row["refs"] if 1 <= i <= len(urls)}
            matches = [name for name, anchors in QUALITY.items() if owned.intersection(anchors)]
            require(len(matches) == 1 and owned, "按质选读来源不在指定范围或归属不唯一")
            require(matches[0] not in quality_seen, "按质选读来源重复")
            quality_seen.add(matches[0])
            require(
                re.search(r"https?://[^\s]+", row["evidence"])
                and len(re.sub(r"https?://[^\s]+", "", row["evidence"]).strip()) >= 4,
                "按质选读缺作品链接或筛选依据",
            )
        refs.extend(row["refs"])
        counts[row["status"]] += 1
    require(sorted(refs) == list(range(1, len(links(doc)) + 1)), "来源链接漏记、越界或重复")
    table = doc.partition("## 持续关注的来源")[2].split("\n## ", 1)[0]
    fixed = {
        urls.index(links(line.split("|")[2])[0]) + 1
        for line in table.splitlines()
        if line.startswith("|") and len(line.split("|")) > 3 and links(line.split("|")[2])
    }
    require(all(len(fixed.intersection(row["refs"])) <= 1 for row in rows), "不能合并不同长期来源")

    def channels(name):
        if name.startswith("Grok") and "简报" in name:
            name = name.replace(" X 简报", " 简报")
        return {c for c in CHANNELS if c in name}

    for ch in CHANNELS:
        require(any(channels(row["name"]) == {ch} for row in rows), "缺少独立渠道 " + ch)
    log = report["discoveryLog"]
    require(isinstance(log, list) and any(log), "缺库外检索")
    require(isinstance(report["newSources"], list), "缺新源评估")
    new = Counter()
    for item in report["newSources"]:
        require(
            all(item[k] for k in ("name", "entry", "reason"))
            and item["decision"] in ("qualified", "watch", "rejected"),
            "缺新源评估依据",
        )
        new[item["decision"]] += 1
    sel = report["selected"]
    require(
        isinstance(sel, dict) and set(sel) == set(manifest["ids"]) and set(sel.values()) <= {"listed", "new", "other"},
        "入选归因不全",
    )
    total = len(rows)
    success = total - counts["blocked"]
    return dict(
        total=total,
        attempted=total,
        success=success,
        rate=f"{success/total:.1%}",
        missed=0,
        status=dict(counts),
        selected=dict(Counter(sel.values())),
        newSources=dict(new),
    )


SLUG = r"(?:yt-[A-Za-z0-9_-]{11}|[a-z0-9]+(?:-[a-z0-9]+)*)"
ARTICLE = re.compile(rf"/daily/articles/({SLUG})/")
ISSUE = re.compile(r"/daily/issues/(\d{4}-\d\d-\d\d)/")


def read_page(root, name):
    path = root / name
    if path.resolve() != path or not path.is_file():
        raise ValueError(f"Missing or linked file: {path}")
    return path.read_text(encoding="utf-8")


def history_unique(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("Duplicate JSON keys")
    return result


def pack(raw):
    data = json.loads(raw, object_pairs_hook=history_unique)
    if not isinstance(data, dict) or not data or any(
        not k.strip() or not isinstance(v, str) or not v.strip() for k, v in data.items()
    ):
        raise ValueError("Invalid translation pack")
    return data


def current_issue(root, day):
    raw = read_page(root, f"data/issues/{day}.js")
    prefix = f'window.MARTINI_DAILY_ISSUES["{day}"] = '
    if raw.count(prefix) != 1:
        raise ValueError("Missing or ambiguous issue assignment")
    data = json.loads(raw.split(prefix)[1].strip().removesuffix(";"), object_pairs_hook=history_unique)
    items = data["articles"]
    ids = {item["id"] for item in items}
    if (
        not items
        or len(ids) != len(items)
        or data["issue"]["date"] != day
        or data["issue"]["count"] != len(items)
        or any(item["issueDate"] != day or not re.fullmatch(SLUG, item["id"]) for item in items)
    ):
        raise ValueError("Invalid issue identity")

    def strings(value):
        if isinstance(value, str):
            yield value.strip()
        elif isinstance(value, (dict, list)):
            for child in value.values() if isinstance(value, dict) else value:
                yield from strings(child)

    return ids, set(strings(data))


class TopicPage(HTMLParser):
    """Collect exact translated text nodes, scoped to the nearest article list item."""

    VOID = set("area base br col embed hr img input link meta param source track wbr".split())

    def __init__(self, topic, raw, keys, refs, uncertain):
        super().__init__()
        self.topic, self.keys = topic, keys
        self.refs, self.uncertain = refs, uncertain
        self.stack, self.rows = [], []
        self.feed(raw)
        self.close()
        if self.stack:
            raise ValueError(f"Unclosed HTML in {topic}")

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        hidden = (
            tag in {"script", "style", "textarea", "noscript", "svg", "template"}
            or a.get("translate") == "no"
            or "language-choice" in (a.get("class") or "").split()
        )
        self.stack.append((tag, a.get("class") or "", hidden or bool(self.stack and self.stack[-1][2])))
        if tag == "li":
            self.rows.append({"articles": [], "issues": [], "nodes": []})
        if tag == "a" and self.rows and not self.stack[-1][2]:
            href = a.get("href") or ""
            for pattern, field in ((ARTICLE, "articles"), (ISSUE, "issues")):
                if match := pattern.fullmatch(href):
                    self.rows[-1][field].append(match[1])
        for name in ("title", "placeholder", "aria-label", "alt"):
            self.node(a.get(name) or "", "@" + name)
        if tag in self.VOID:
            self.stack.pop()

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        if tag not in self.VOID:
            self.handle_endtag(tag)

    def handle_data(self, text):
        self.node(text, "")

    def node(self, text, suffix):
        key = text.strip()
        if key not in self.keys or (self.stack and self.stack[-1][2]):
            return
        if not self.rows:
            self.uncertain[key].add(self.topic)
            return
        field = (
            "/".join(
                t + ("." + c if c else "")
                for t, c, _ in self.stack
                if t in {"section", "li", "a", "small", "p", "time"}
            )
            + suffix
        )
        self.rows[-1]["nodes"].append((key, field))

    def handle_endtag(self, tag):
        if not self.stack or self.stack.pop()[0] != tag:
            raise ValueError(f"Unbalanced HTML in {self.topic}")
        if tag != "li":
            return
        dates = [day for row in self.rows for day in row["issues"]]
        row = self.rows.pop()
        for key, field in row["nodes"]:
            if len(row["articles"]) != 1 or len(dates) > 1:
                self.uncertain[key].add(self.topic)
                continue
            ref = self.topic, row["articles"][0], field, dates[0] if dates else ""
            self.refs[key][ref] += 1


def references(pages, keys):
    refs, uncertain = defaultdict(Counter), defaultdict(set)
    for topic, raw in pages.items():
        TopicPage(topic, raw, keys, refs, uncertain)
    return refs, uncertain


def details(refs):
    return [
        dict(topic=topic, article=article, field=field, issue=issue, count=n)
        for (topic, article, field, issue), n in sorted(refs.items())
    ]


def classify(old, new, old_pages, new_pages, current, ids, issue_strings, day):
    keys = old.keys() | new.keys()
    before, unknown_old = references(old_pages, keys)
    after, unknown_new = references(new_pages, keys)
    rows = []
    for key in sorted(keys):
        a, b = before[key], after[key]
        reasons = []
        if key in current:
            reasons.append("current_dictionary")
        if key in issue_strings:
            reasons.append("current_issue_text")
        if any(article in ids or issue == day for _, article, _, issue in b):
            reasons.append("current_article")
        if reasons:
            status = "current"
        elif key not in old:
            status = "new_key"
        elif key not in new:
            status = "removed_key"
        elif old[key] != new[key]:
            status = "changed_value"
        elif not a or not b or unknown_old[key] or unknown_new[key]:
            status = "manual_review"
            reasons.append("missing_or_ambiguous_reference")
        elif b - a:
            status = "new_reference"
        elif a - b:
            status = "removed_reference"
        else:
            status = "historical_only"
        rows.append(
            dict(
                key=key,
                status=status,
                reasons=reasons,
                old_en=old.get(key),
                new_en=new.get(key),
                old_refs=details(a),
                new_refs=details(b),
                added=details(b - a),
                removed=details(a - b),
                uncertain_old=sorted(unknown_old[key]),
                uncertain_new=sorted(unknown_new[key]),
            )
        )
    return dict(day=day, counts=dict(Counter(r["status"] for r in rows)), entries=rows)


def historical_audit(old_dir, new_dir, day):
    if date.fromisoformat(day).isoformat() != day:
        raise ValueError("Expected YYYY-MM-DD")
    old_dir, new_dir = Path(old_dir).resolve(), Path(new_dir).resolve()

    def pages(root):
        return {p.parent.name: read_page(root, p.relative_to(root)) for p in sorted(root.glob("topics/*/index.html"))}

    old, new = (pack(read_page(root, "data/en/topics.json")) for root in (old_dir, new_dir))
    current = pack(read_page(new_dir, f"data/en/{day}.json"))
    ids, strings = current_issue(new_dir, day)
    return classify(old, new, pages(old_dir), pages(new_dir), current, ids, strings, day)
