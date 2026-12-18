"""Create optional English reading packs from a public build. No private inputs."""
import argparse
import json
import re
import subprocess
from tempfile import TemporaryDirectory
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HAN = re.compile(r'[\u3400-\u9fff]')


class PublicText(HTMLParser):
    def __init__(self):
        super().__init__()
        self.reading = False
        self.strings = set()

    def handle_starttag(self, tag, attrs):
        if tag == "body":
            self.reading = True
        if self.reading:
            for attr, value in attrs:
                if attr in ("alt", "title") and value:
                    self.handle_data(value)

    def handle_endtag(self, tag):
        if tag == "body":
            self.reading = False

    def handle_data(self, data):
        data = data.strip()
        # The footer signature is identical in both languages, including historical issues.
        if data == "By 梦婷Montane":
            return
        if self.reading and HAN.search(data) and not re.fullmatch(
                r'(?:\d{4}年\d+月\d+日(?:日报)?|第\s*\d+\s*期|\d{4}-\d\d-\d\d .{1,6}|星期. · .+|\d+ 条内容)', data):
            self.strings.add(data)


DRAFT_START = "2026-12-19"


def searchable(item):
    # The reading UI also looks up individual fields for English search.
    for name, fields in (
        (None, "title summary source sourceType topic whyRead"),
        ("book", "title author publisher genre edition whyRead startHere"),
        ("podcast", "participants duration"),
        ("research", "question findings limitations implications"),
        ("somaFlow", "focus reflection"),
        ("image", "credit alt"),
    ):
        obj = (item.get(name) or {}) if name else item
        for key in fields.split():
            value = obj.get(key)
            if isinstance(value, str):
                yield value
    yield from item.get("tags", [])


def collect(daily):
    packs = {}
    for path in sorted((daily / 'data/issues').glob('????-??-??.js'), reverse=True):
        issue = json.loads(path.read_text().split('] = ', 1)[1].strip().rstrip(';'))
        parser = PublicText()
        parser.feed((daily / 'issues' / path.stem / 'index.html').read_text())
        for item in issue['articles']:
            parser.reading = True
            parser.handle_data(item.get('dateLabel') or '')
            if path.stem >= DRAFT_START:
                for text in searchable(item):
                    parser.handle_data(text)
            parser.reading = False
            parser.feed((daily / 'articles' / item['id'] / 'index.html').read_text())
        packs[path.stem] = parser.strings
    parser = PublicText()
    for path in [daily / 'about/index.html', *daily.glob('topics/*/index.html')]:
        parser.feed(path.read_text())
    packs['topics'] = parser.strings
    shared = set.intersection(*packs.values()) if packs else set()
    # The reader always loads common.json. A new edition must not require
    # moving previously shared labels into otherwise frozen historical packs.
    common = daily / 'data/en/common.json'
    if common.is_file():
        shared = set(json.loads(common.read_text())) & set.union(*packs.values())
    packs['common'] = shared
    for key, values in packs.items():
        if key != 'common':
            values.difference_update(shared)
    return packs


def translate(model_dir, pending, cache_file):
    if model_dir.suffix == '.gguf':
        rows = sorted(pending, key=lambda key: (-len(key), key))
        with TemporaryDirectory() as temp:
            source = Path(temp) / 'inputs.json'
            result = Path(temp) / 'outputs.json'
            source.write_text(json.dumps(rows, ensure_ascii=False))
            subprocess.run(['node', ROOT / 'scripts/translation/translate.mjs',
                            model_dir.resolve(), source, result], check=True)
            translated = json.loads(result.read_text())
            with cache_file.open('a', encoding='utf-8') as output:
                for pair in zip(rows, translated, strict=True):
                    output.write(json.dumps(pair, ensure_ascii=False) + '\n')
        return
    from mlx_lm import load, batch_generate
    model, tokenizer = load(str(model_dir))
    ordered = sorted(pending, key=len, reverse=True)
    with cache_file.open('a', encoding='utf-8') as output:
        for start in range(0, len(ordered), 40):
            group = ordered[start:start + 40]
            prompts = []
            for source in group:
                prompt = '将以下文本翻译为英语，注意只需要输出翻译后的结果，不要额外解释：\n\n' + source
                prompts.append(tokenizer.apply_chat_template([{'role': 'user', 'content': prompt}],
                                                            tokenize=True, add_generation_prompt=True))
            result = batch_generate(model, tokenizer, prompts, max_tokens=max(48, len(group[0]) * 2 + 20))
            for source, target in zip(group, result.texts, strict=True):
                if not target.strip():
                    raise ValueError("Model returned an empty translation")
                output.write(json.dumps([source, target.strip()], ensure_ascii=False) + '\n')
            output.flush()
            if start % 400 == 0:
                print(start + len(group), '/', len(ordered), flush=True)


def save(packs, cache, folder):
    folder.mkdir(parents=True, exist_ok=True)
    for day, texts in packs.items():
        entries = {s: cache[s] for s in sorted(texts) if cache.get(s)}
        body = json.dumps(entries, ensure_ascii=False, indent=1)
        (folder / (day + '.json')).write_text(body + '\n', encoding='utf-8')


def verify(packs, folder):
    errors = []
    for key, entries in packs.items():
        path = folder / (key + '.json')
        translations = json.loads(path.read_text()) if path.is_file() else {}
        missing = [s for s in entries if not isinstance(translations.get(s), str) or not translations[s].strip()]
        if missing or not path.is_file():
            errors.append(f"{key}: {len(missing)} missing")
    if errors:
        raise ValueError("\n".join(errors))
    print(f"Verified {len(packs)} packs covering {len(set.union(*packs.values()))} unique strings.")


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('daily', type=Path)
    cli.add_argument('--model', type=Path)
    cli.add_argument('--output', type=Path, default=ROOT / 'data/en')
    cli.add_argument('--cache', type=Path, help='Local resumable working file (outside the public directory)')
    cli.add_argument('--check', action='store_true', help='Verify coverage without writing or loading the model')
    args = cli.parse_args()
    if not (args.daily / "data/issues").is_dir() or not (args.daily / "index.html").is_file():
        cli.error("Point daily at the generated /daily/ directory")
    packs = collect(args.daily)
    if args.check:
        try:
            verify(packs, args.output)
        except ValueError as error:
            cli.error(str(error))
        return
    if any(day >= DRAFT_START for day in packs if day[:1].isdigit()):
        cli.error('Use bilingual_draft.py for private preparation. Publication is check-only.')
    if args.cache is None:
        cli.error('Generation requires --cache')
    cache = {}
    if args.cache.exists():
        cache.update(dict(map(json.loads, args.cache.read_text().splitlines())))
    # Published corrections always override raw machine output.
    for path in args.output.glob('*.json'):
        cache.update(json.loads(path.read_text()))
    pending = set.union(*packs.values()) - cache.keys()
    print('Missing:', len(pending), 'characters:', sum(map(len, pending)), flush=True)
    if pending and args.model:
        translate(args.model, pending, args.cache)
        generated = dict(map(json.loads, args.cache.read_text().splitlines()))
        cache.update({s: generated[s] for s in pending})
    elif pending:
        raise SystemExit('Provide --model for missing translations')
    save(packs, cache, args.output)


if __name__ == '__main__':
    main()
