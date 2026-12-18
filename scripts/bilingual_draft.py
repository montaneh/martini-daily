"""Prepare private bilingual drafts. Public builds only run check."""
import argparse
import datetime
import hashlib
import json
from pathlib import Path

from translate_reading import DRAFT_START, HAN, collect
from translation.quality import validate_pair

REVIEW = ('numbers', 'names', 'scope', 'pages')


def unique(rows):
    data = dict(rows)
    if len(data) != len(rows):
        raise ValueError("Duplicate JSON key")
    return data


def read(path):
    return json.loads(path.read_bytes(), object_pairs_hook=unique)


def write(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=1, sort_keys=True) + '\n',
                    encoding='utf-8')


def read_issue(daily, day):
    if datetime.date.fromisoformat(day).isoformat() != day:
        raise ValueError('Noncanonical date')
    src = (daily / f'data/issues/{day}.js').read_text()
    issue = json.loads(src.split(f'["{day}"] = ', 1)[1].strip().rstrip(';'))
    if issue['issue']['date'] != day or not issue['articles']:
        raise ValueError("Wrong or empty issue")
    return issue


def dictionary(folder, exclude=()):
    cache = {}
    for path in sorted(folder.glob('*.json')):
        if path.stem in exclude:
            continue
        rows = read(path)
        if not isinstance(rows, dict):
            raise ValueError(f"Invalid pack {path.name}")
        for key, value in rows.items():
            if not key.strip() or not isinstance(value, str) or not value.strip():
                raise ValueError(f"Empty translation in {path.name}: {key[:60]}")
            if cache.setdefault(key, value) != value:
                raise ValueError(f"Conflicting translations in {path.name}: {key[:60]}")
    return cache


def review_pairs(pairs):
    errors = []
    for zh, en in pairs.items():
        reasons = []
        if not isinstance(en, str) or not en.strip():
            reasons.append('missing English')
        else:
            if HAN.search(en) and not (zh == en and zh.startswith('MontaneDAILY, also known by')):
                reasons.append('untranslated text')
            reasons.extend(validate_pair(zh, en))
        if reasons:
            errors.append(f"{zh[:80]} · {', '.join(reasons)}")
    if errors:
        raise ValueError('\n'.join(errors[:20]) + f'\n{len(errors)} unresolved pairs')


def check(daily, day=None):
    folder = daily / 'data/en'
    packs = collect(daily)
    days = sorted(key for key in packs if key[:1].isdigit())
    if not days or (day and day != days[-1]):
        raise ValueError("Expected the current complete build")
    day = days[-1]
    issue = read_issue(daily, day)
    dictionary(folder)
    for name, keys in packs.items():
        actual = read(folder / f'{name}.json')
        missing = keys - actual.keys()
        if missing:
            raise ValueError(f"{name}: {len(missing)} missing, including {min(missing)[:80]}")
        if name in (day, 'topics') and day >= DRAFT_START and actual.keys() - keys:
            raise ValueError(f'{name}: unexpected keys in the public pack')
        if name == 'topics' or name in days and name >= DRAFT_START:
            review_pairs(actual)
    print(f"Verified {day}, {len(issue['articles'])} articles and {len(packs)} reading packs")
    return issue


def pending(daily, day):
    read_issue(daily, day)
    packs = collect(daily)
    if max(k for k in packs if k[:1].isdigit()) != day:
        raise ValueError('Expected latest issue')
    previous = dictionary(daily / 'data/en', exclude=(day,))
    wanted = packs[day] | packs['topics']
    return packs, previous, wanted - previous.keys()


def pack(daily, day, translations, out):
    packs, previous, missing = pending(daily, day)
    supplied = read(translations)
    if not isinstance(supplied, dict) or set(supplied) != missing:
        raise ValueError('Provide exactly the keys emitted by missing, with reviewed English values')
    combined = {**previous, **supplied}
    maps = {key: {zh: combined[zh] for zh in packs[key]} for key in (day, 'topics')}
    for rows in maps.values():
        review_pairs(rows)
    out.mkdir(parents=True, exist_ok=True)
    if (out / 'en-review.json').exists() or (out / 'manifest.json').exists():
        raise ValueError('Review already recorded or draft frozen')
    for key, rows in maps.items():
        write(out / f'en-{key}.json', rows)
    print(f'Prepared {len(missing)} new translations for private review')


def attest(daily, day, out, reviewed):
    if set(reviewed) != set(REVIEW):
        raise ValueError('Confirm all four checks after reading both versions')
    issue = check(daily, day)
    edition_name, notes_name = f'edition-{day}.json', f'notes-{day}.json'
    edition = read(out / edition_name)
    ids = [item['id'] for item in issue['articles']]
    if (issue['articles'] != edition['articles'] or edition['issue']['date'] != day
            or set(read(out / notes_name)) != set(ids)):
        raise ValueError('Mismatch with original draft')
    files = [edition_name, notes_name]
    for key in (day, 'topics'):
        name = f'en-{key}.json'
        if (out / name).read_bytes() != (daily / f'data/en/{key}.json').read_bytes():
            raise ValueError(f'Preview differs from draft {name}')
        files.append(name)
    if (out / 'manifest.json').exists():
        raise ValueError('Draft already frozen')
    review = dict(issueDate=day, ids=ids, checks=dict.fromkeys(REVIEW, True),
                  sha256={k: hashlib.sha256((out / k).read_bytes()).hexdigest() for k in files})
    with (out / 'en-review.json').open('x', encoding='utf-8') as stream:
        json.dump(review, stream, ensure_ascii=False, indent=2)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    sub = cli.add_subparsers(dest='mode', required=True)
    for name in ('missing', 'pack', 'check', 'review'):
        cmd = sub.add_parser(name)
        cmd.add_argument('daily', type=Path)
        cmd.add_argument('day', nargs='?' if name == 'check' else None)
        if name != 'check':
            cmd.add_argument('--out', type=Path, required=True)
        if name == 'pack':
            cmd.add_argument('--translations', type=Path, required=True)
        if name == 'review':
            cmd.add_argument('--reviewed', nargs='+', choices=REVIEW, required=True)
    args = cli.parse_args()
    try:
        if args.mode == 'missing':
            _, _, keys = pending(args.daily, args.day)
            with args.out.open('x', encoding='utf-8') as out:
                json.dump(dict.fromkeys(sorted(keys), ''), out, ensure_ascii=False, indent=1)
            print(f'{len(keys)} strings to translate')
        elif args.mode == 'pack':
            pack(args.daily, args.day, args.translations, args.out)
        elif args.mode == 'review':
            attest(args.daily, args.day, args.out, args.reviewed)
        else:
            check(args.daily, args.day)
    except (OSError, ValueError, KeyError, IndexError) as error:
        cli.error(str(error))


if __name__ == '__main__':
    main()
