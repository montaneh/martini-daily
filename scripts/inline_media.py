"""Render publisher visuals without modifying articles or executing external markup."""
import json
import re
from html import escape
from urllib.parse import parse_qs, urlsplit


def safe_url(value, suffixes=()):
    url = urlsplit(value)
    if (url.scheme != "https" or not re.fullmatch(r"[a-z0-9.-]+\.[a-z]{2,}", url.netloc)
            or url.netloc.endswith((".local", ".internal", ".localhost", ".lan", ".home.arpa"))
            or re.search(r'[\s\\<>"\x00-\x1f]', value)
            or (suffixes and not url.path.lower().endswith(suffixes))
            or set(parse_qs(url.query, keep_blank_values=True)) - {"w", "h", "q", "fm", "fit"}):
        raise ValueError("Expected a stable public media address")
    return escape(value, quote=True)


def step_chart(chart):
    """Replot the numeric series. Preserve the source's step-after interpolation."""
    xmax, ymax = chart["axis"]
    points = chart["points"]
    if not (xmax > 0 and ymax > 0 and len(points) >= 2
            and all(0 <= x <= xmax and 0 <= y <= ymax for x, y in points)
            and all(p[0] <= q[0] for p, q in zip(points, points[1:]))):
        raise ValueError("Invalid chart series")
    left, top, width, height = 42, 10, 290, 89
    def xy(x, y):
        return left + width * x / xmax, top + height * (1 - y / ymax)
    def label(x, y, text, align="middle"):
        return f'<text x="{x:g}" y="{y:g}" text-anchor="{align}">{text}</text>'
    lines = []
    for fraction in (0, .5, 1):
        x, y = xy(fraction*xmax, fraction*ymax)
        lines.append(f'<path class="chart-grid" d="M{left} {y:g}h{width}"/>')
        lines.append(label(left-7, y+4, f"{fraction*ymax:.0%}", "end"))
        lines.append(label(x, 118, f"{fraction*xmax:g}h"))
    px, py = xy(*points[0])
    path = f"M{px:g} {py:g}"
    for x, y in points[1:]:
        px, py = xy(x, y)
        path += f"H{px:.2f}V{py:.2f}"
    final = points[-1][1]*100
    value = ("+" if chart.get("delta") else "") + f"{final:g}%"
    return (f'<div class="chart-heading"><span>{escape(chart["title"])}</span><strong>{value}</strong></div>'
            f'<svg viewBox="0 0 354 126" aria-hidden="true" focusable="false">{"".join(lines)}'
            f'<path class="chart-line" d="{path}"/><circle cx="{px:g}" cy="{py:g}" r="4"/></svg>')


def visual_markup(visual):
    page, credit, alt = safe_url(visual["page"]), escape(visual["credit"]), escape(visual["alt"])
    types = set(visual) & {"video", "src", "chart", "embed"}
    if len(types) != 1 or not credit or not alt:
        raise ValueError("Expected one visual with credit and description")
    screenshot = visual.get("entryScreenshot") is True
    if screenshot and (types != {"src"} or not visual.get("license")):
        raise ValueError("Expected a source screenshot with documented reuse basis")
    image_types = (".jpg", ".jpeg", ".png", ".gif", ".webp", ".svg", ".avif")
    if "embed" in types:
        url = visual["embed"]
        if not re.fullmatch(r"https://www\.youtube-nocookie\.com/embed/[a-zA-Z0-9_-]{11}", url):
            raise ValueError("Expected an official YouTube player")
        media = (f'<iframe src="{url}" title="{alt}" class="source-video-frame" '
                 'loading="lazy" referrerpolicy="strict-origin-when-cross-origin" '
                 'allow="encrypted-media; picture-in-picture" allowfullscreen></iframe>')
    elif "video" in types:
        src = safe_url(visual["video"], (".mp4", ".webm", ".m4v"))
        poster = f' poster="{safe_url(visual["poster"], image_types)}"' if visual.get("poster") else ""
        media = (f'<video controls playsinline loading="lazy" preload="metadata" aria-label="{alt}"'
                 f'{poster} src="{src}"></video>')
    elif "chart" in types:
        media = f'<div role="img" aria-label="{alt}" class="source-chart">{step_chart(visual["chart"])}</div>'
    else:
        src = safe_url(visual["src"], image_types)
        target = page if screenshot else src
        media = (f'<a href="{target}" target="_blank" rel="noopener noreferrer">'
                 f'<img loading="lazy" decoding="async" referrerpolicy="no-referrer" src="{src}" alt="{alt}"></a>')
    attribution = f'<a href="{page}" target="_blank" rel="noopener noreferrer">{credit}</a>'
    if visual.get("license") and visual["license"] != visual["page"]:
        attribution += f' · <a href="{safe_url(visual["license"])}" target="_blank" rel="noopener noreferrer">许可</a>'
    if screenshot:
        return f'<figure class="source-entry-screenshot">{media}<figcaption><span>原文入口截图</span> · {attribution}</figcaption></figure>'
    return f'<figure>{media}<figcaption>{attribution}</figcaption></figure>'


def prepare_visuals(source, items):
    path = source / "data" / "media-links.json"
    records = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}
    cards = {}
    for item in items:
        item.pop("_visual", None)
        item.pop("_visual_has_video", None)
        key = item["id"]
        record = records.get(key)
        image = item.get("image") or {}
        # New editions can keep an official MP4 in the existing, credited media field.
        if urlsplit(image.get("src", "")).path.lower().endswith((".mp4", ".webm", ".m4v")):
            if record:
                raise ValueError(f"Multiple primary visual sources for {key}")
            video = dict(image, video=image["src"])
            del video["src"]
            record = dict(source=item["url"], visuals=[video])
        if record is None:
            continue
        if record.get("source") != item["url"] or not record.get("visuals"):
            raise ValueError(f"Visual source mismatch for {key}")
        visuals = sorted(record["visuals"], key=lambda v: not ("video" in v or "embed" in v))
        if any(v.get("entryScreenshot") is True and v.get("page") != item["url"] for v in visuals):
            raise ValueError(f"Screenshot must link to the original source for {key}")
        item["_visual_has_video"] = "video" in visuals[0] or "embed" in visuals[0]
        figures = "".join(visual_markup(visual) for visual in visuals)
        cards[key] = item["_visual"] = f'<div class="source-visual">{figures}</div>'
    return cards
