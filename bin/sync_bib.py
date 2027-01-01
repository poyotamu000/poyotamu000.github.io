#!/usr/bin/env python3
"""Generate _bibliography/papers.bib from the lab bibliography (bib-2).

Usage:
    python3 bin/sync_bib.py             # update papers.bib and paper_extras.yml
    python3 bin/sync_bib.py --dry-run   # only show what would change
    python3 bin/sync_bib.py --arxiv     # also look up missing arXiv IDs by title

Sources (bib-2 itself is only ever read):
- <bib-2>/jsk??.bib                    my papers, and "Prize:" entries for awards
- _bibliography/not_in_bib2.bib        papers that are not registered in bib-2
- _data/paper_extras.yml               arXiv, video, project page, award, selected, ...

News entries are written for new papers: one per journal paper (_news/paper_*.md)
and one per conference (_news/conf_*.md), which gives the number of papers and is
updated when more of them are registered. They can be edited or deleted freely.

bib-2 is expected next to this repository; use --bib2 or $BIB2_DIR otherwise.
"""

from __future__ import annotations

import argparse
import calendar
import datetime
import os
import re
import subprocess
import sys
import time
import unicodedata
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
PAPERS = ROOT / "_bibliography/papers.bib"
MANUAL = ROOT / "_bibliography/not_in_bib2.bib"
EXTRAS = ROOT / "_data/paper_extras.yml"
NEWS = ROOT / "_news"

ME = re.compile(r"Akihiro\s+Miki|Miki\s*,\s*Akihiro|三木\s*章寛", re.IGNORECASE)
JAPANESE = re.compile(r"[ぁ-んァ-ヶ一-龠]")
MONTHS = [
    "January", "February", "March", "April", "May", "June",
    "July", "August", "September", "October", "November", "December",
]  # fmt: skip

GROUPS = {
    "international_journal": "International Journals",
    "international_conference": "International Conferences",
    "domestic_journal": "Domestic Journals",
    "domestic_conference": "Domestic Conferences",
}
# Fields copied from bib-2. This is a whitelist so that nothing else in the
# private repository ends up on the public site.
BIB_FIELDS = [
    "author", "title", "journal", "booktitle", "volume", "number",
    "pages", "publisher", "month", "year", "note", "doi",
]  # fmt: skip
# Fields offered as blanks for each new paper in paper_extras.yml.
STUB_FIELDS = ["arxiv", "video", "html", "award", "selected"]
EXTRA_FIELDS = STUB_FIELDS + ["website", "pdf", "code", "pubtype"]
CONTROL_FIELDS = ["hide"]
# bib-2 keys end with the conference (RSJ2026); these are spelled differently there.
CONFERENCE_NAMES = {"HUMANOIDS": "Humanoids", "ROBOMEC": "ROBOMECH", "ROBOSYM": "Robotics Symposia"}
IGNORED_PRIZES = "_ignored_prizes"
STUB_MARKER = "# ---- papers (newest first) ----"


def fail(message: str) -> None:
    sys.exit(f"エラー: {message}")


# ---------------------------------------------------------------- BibTeX


def read_bib(path: Path) -> str:
    raw = path.read_bytes()
    for encoding in ("utf-8", "euc_jp", "cp932"):
        try:
            return raw.decode(encoding)
        except UnicodeDecodeError:
            continue
    fail(f"{path} の文字コードを判別できません")


def read_value(text: str, i: int, macros: dict[str, str]) -> tuple[str, int]:
    """Read one field value ({...}, "...", macro, or a # b) starting at i."""
    parts = []
    while True:
        while i < len(text) and text[i].isspace():
            i += 1
        if i < len(text) and text[i] in '{"':
            closing = "}" if text[i] == "{" else '"'
            start = i = i + 1
            depth = 0
            while i < len(text) and not (text[i] == closing and depth == 0):
                depth += {"{": 1, "}": -1}.get(text[i], 0)
                i += 1
            parts.append(text[start:i])
            i += 1
        else:
            start = i
            while i < len(text) and text[i] not in ",#}\n":
                i += 1
            token = text[start:i].strip()
            if token and not token.isdigit() and token.lower() not in macros:
                if token[:3].lower() not in [m[:3].lower() for m in MONTHS]:
                    print(f"注意: 未定義の文字列マクロ {token}")
            parts.append(macros.get(token.lower(), token))
        while i < len(text) and text[i].isspace():
            i += 1
        if i < len(text) and text[i] == "#":
            i += 1
            continue
        return re.sub(r"\s+", " ", "".join(parts)).strip(), i


def parse_bib(text: str, macros: dict[str, str]) -> list[dict]:
    """Return entries as {"type", "key", "fields"}; adds @string to macros."""
    entries = []
    position = 0
    for match in re.finditer(r"^[ \t]*@(\w+)\s*\{", text, re.MULTILINE):
        if match.start() < position:
            continue
        kind = match.group(1).lower()
        i, depth = match.end(), 1
        while i < len(text) and depth:
            depth += {"{": 1, "}": -1}.get(text[i], 0)
            i += 1
        position = i
        body = text[match.end() : i - 1]
        if kind == "string":
            name, _, value = body.partition("=")
            macros[name.strip().lower()] = read_value(value, 0, macros)[0]
            continue
        if kind in ("comment", "preamble"):
            continue
        key, _, rest = body.partition(",")
        fields: dict[str, str] = {}
        j = 0
        field = re.compile(r"[\s,]*([A-Za-z_]+)\s*=")
        while True:
            found = field.match(rest, j)
            if not found:
                newline = rest.find("\n", j + 1)
                if newline < 0:
                    break
                j = newline
                continue
            value, j = read_value(rest, found.end(), macros)
            fields.setdefault(found.group(1).lower(), value)
        entries.append({"type": kind, "key": key.strip(), "fields": fields})
    return entries


def clean_authors(value: str) -> str:
    """Normalize to "A and B and C" (bib-2 also has "A, B, C and D")."""
    names = [n.strip() for n in re.split(r"\s+and\s+|^and\s+", value) if n.strip()]
    names = [re.sub(r"^and\s+", "", n) for n in names]
    if any(n.count(",") > 1 for n in names):
        names = [n.strip() for chunk in names for n in chunk.split(",") if n.strip()]
    return " and ".join(names)


def space_names(papers: list[dict], entries: list[dict]) -> None:
    """Rewrite "三木章寛" as "三木 章寛" when any bib-2 entry has the spaced form.

    The site needs the space to recognize (and embolden) the owner's name.
    """
    spaced = {}
    for entry in entries:
        for name in clean_authors(entry["fields"].get("author", "")).split(" and "):
            if JAPANESE.search(name) and " " in name:
                spaced[name.replace(" ", "")] = name
    for paper in papers:
        names = paper["fields"]["author"].split(" and ")
        paper["fields"]["author"] = " and ".join(spaced.get(name, name) for name in names)


def month_number(value: str) -> int:
    value = value.strip().lower()
    if value.isdigit():
        return int(value) if 1 <= int(value) <= 12 else 0
    names = [m[:3].lower() for m in MONTHS]
    return names.index(value[:3]) + 1 if value[:3] in names else 0


def normalized(text: str) -> str:
    return re.sub(r"[\W_]+", "", unicodedata.normalize("NFKC", text).lower())


# --------------------------------------------------------------- sources


def to_paper(entry: dict) -> dict:
    """Reduce a BibTeX entry to the fields used on the site."""
    source = entry["fields"]
    fields = {name: source[name].replace(r"\&", "&") for name in BIB_FIELDS if source.get(name)}
    fields["author"] = clean_authors(fields.get("author", ""))
    is_article = entry["type"] == "article"
    if is_article:
        fields.pop("booktitle", None)
    elif "journal" in fields and "booktitle" in fields:
        # Proceedings printed in a journal supplement: the volume and number
        # belong to the journal, not to the conference shown on the site.
        for name in ("journal", "volume", "number"):
            fields.pop(name, None)
    if "month" in fields:
        month = month_number(fields.pop("month"))
        if month:
            fields["month"] = MONTHS[month - 1]
    if "doi" in fields:
        fields["doi"] = re.sub(r"^https?://(dx\.)?doi\.org/", "", fields["doi"])
    japanese = JAPANESE.search(fields.get("title", "") + fields["author"])
    fields["pubtype"] = source.get("pubtype") or "{}_{}".format(
        "domestic" if japanese else "international", "journal" if is_article else "conference"
    )
    return {"type": entry["type"], "key": entry["key"], "fields": fields}


def load_bib2(directory: Path) -> tuple[list[dict], list[dict]]:
    """Return (my papers, my prizes) from bib-2."""
    files = sorted(directory.glob("jsk[0-9][0-9].bib"))
    if not files:
        fail(f"{directory} に bib-2 が見つかりません。--bib2 で場所を指定してください")
    common: dict[str, str] = {}
    if (directory / "names.bib").exists():
        parse_bib(read_bib(directory / "names.bib"), common)
    papers, prizes, everyone = [], [], []
    for path in files:
        text = read_bib(path)
        if not ME.search(text):
            continue
        entries = parse_bib(text, dict(common))
        everyone += entries
        for entry in entries:
            if not ME.search(" ".join(entry["fields"].get(f, "") for f in ("author", "eauthor", "jauthor"))):
                continue
            if entry["key"].startswith("Prize:"):
                prizes.append(entry)
            elif entry["type"] in ("article", "inproceedings", "incollection"):
                papers.append(to_paper(entry))
            else:
                print(f"注意: {entry['key']} は種別 {entry['type']} なので載せません")
    space_names(papers, everyone)
    return papers, prizes


def load_papers() -> list[dict]:
    """Return the papers currently in papers.bib."""
    papers = []
    for entry in parse_bib(read_bib(PAPERS), {}) if PAPERS.exists() else []:
        paper = to_paper(entry)
        paper["fields"].update({k: v for k, v in entry["fields"].items() if k in EXTRA_FIELDS and v})
        papers.append(paper)
    return papers


def load_extras(text: str) -> tuple[dict[str, dict], list[str]]:
    # BaseLoader keeps every value as text, so 2411.09560 does not lose its 0.
    try:
        data = yaml.load(text, Loader=yaml.BaseLoader) or {}
    except yaml.YAMLError as error:
        fail(f"{EXTRAS.name} を読めません:\n{error}")
    ignored = data.pop(IGNORED_PRIZES, None) or []
    extras = {key: {k: v for k, v in (block or {}).items() if v} for key, block in data.items()}
    return extras, ignored


def check_extras(key: str, extra: dict) -> dict:
    """Validate the extra fields of a paper, accepting pasted arXiv URLs."""
    result = dict(extra)
    for name, value in extra.items():
        if name not in BIB_FIELDS + EXTRA_FIELDS + CONTROL_FIELDS:
            fail(f"{key}: 項目名 {name} は使えません(打ち間違い?)")
        if name in ("video", "website", "code") and not re.match(r"https?://", value):
            fail(f"{key}: {name} はURLで書いてください: {value}")
    if "arxiv" in result:
        found = re.search(r"\d{4}\.\d{4,5}", result["arxiv"])
        if not found:
            fail(f"{key}: arXiv番号を読み取れません: {result['arxiv']}")
        result["arxiv"] = found.group(0)
    if result.get("pubtype", "international_journal") not in GROUPS:
        fail(f"{key}: pubtype は {', '.join(GROUPS)} のどれかです")
    for name in ("selected", "hide"):
        if result.get(name, "true").lower() not in ("true", "false"):
            fail(f"{key}: {name} は true か空欄です")
        if result.get(name, "").lower() == "false":
            result.pop(name)
    return result


# ----------------------------------------------------- paper_extras.yml


def set_extra(text: str, paper: dict, values: dict[str, str]) -> str:
    """Write values into the paper's block, adding the block at the top if needed.

    The file is edited as text so that comments and ordering are preserved.
    """
    header = f"{paper['key']}:"
    lines = [line.rstrip() for line in text.split("\n")]
    if header not in lines:
        fields = paper["fields"]
        title = re.sub(r"[{}]", "", fields["title"])
        block = [f"# {fields['year']} | {title}", header] + [f"  {name}:" for name in STUB_FIELDS] + [""]
        at = lines.index(STUB_MARKER) + 2
        lines[at:at] = block
    start = lines.index(header) + 1
    end = start
    while end < len(lines) and lines[end].startswith("  "):
        end += 1
    for name, value in values.items():
        line = f"  {name}: {yaml_scalar(value)}"
        for i in range(start, end):
            if re.match(rf"  {name}\s*:", lines[i]):
                lines[i] = line
                break
        else:
            lines.insert(end, line)
            end += 1
    return "\n".join(lines)


def yaml_scalar(value: str) -> str:
    if re.match(r"^[^\s\"'#&*!|>%@`\[\]{},?:-][^#]*$", value) and ": " not in value and not value.endswith(":"):
        return value
    return '"' + value.replace("\\", "\\\\").replace('"', '\\"') + '"'


def find_arxiv(title: str) -> str | None:
    """Look up a title on arXiv; only an exact title match is accepted."""
    plain = re.sub(r"[^\w\s-]", " ", re.sub(r"[{}]", "", title))
    query = urllib.parse.urlencode({"search_query": f'ti:"{" ".join(plain.split())}"', "max_results": 5})
    request = urllib.request.Request(
        f"https://export.arxiv.org/api/query?{query}", headers={"User-Agent": "sync-bib/1.0"}
    )
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            feed = ET.fromstring(response.read())
    except (OSError, ET.ParseError) as error:
        fail(f"arXiv に問い合わせできませんでした。何も書き換えていません: {error}")
    atom = "{http://www.w3.org/2005/Atom}"
    for item in feed.iter(f"{atom}entry"):
        if normalized(item.findtext(f"{atom}title", "")) == normalized(title):
            found = re.search(r"\d{4}\.\d{4,5}", item.findtext(f"{atom}id", ""))
            if found:
                return found.group(0)
    return None


# ---------------------------------------------------------------- output


def order(paper: dict) -> tuple[int, int]:
    """Newest first; papers without a month come first within their year.

    Python's sort is stable, so ties keep the order they already had.
    """
    fields = paper["fields"]
    return -int(fields.get("year", "0")), -(month_number(fields.get("month", "")) or 13)


def render(papers: list[dict]) -> str:
    out = [
        "---",
        "---",
        "",
        "% このファイルは bin/sync_bib.py が bib-2 から自動生成します。直接編集しないでください。",
        "% arXiv や動画などの追加情報は _data/paper_extras.yml に書きます。",
        "",
    ]
    names = BIB_FIELDS + EXTRA_FIELDS
    for group, heading in GROUPS.items():
        out += [f"%%%%%%%%%% {heading} %%%%%%%%%%", ""]
        for paper in papers:
            fields = paper["fields"]
            if fields["pubtype"] != group:
                continue
            out.append(f"@{paper['type']}{{{paper['key']},")
            out += [f"  {name}={{{fields[name]}}}," for name in names if fields.get(name)]
            out += ["}", ""]
    return "\n".join(out)


def match_papers(before: list[dict], after: list[dict]) -> tuple[list[tuple[dict | None, dict]], list[dict]]:
    """Pair each paper with its previous version, by key and then by title.

    The title covers keys renamed in bib-2. Returns the pairs (None for a new
    paper) and the previous papers that are left over.
    """
    left = {p["key"]: p for p in before}
    matches = {p["key"]: left.pop(p["key"]) for p in after if p["key"] in left}
    for paper in after:
        if paper["key"] not in matches:
            title = normalized(paper["fields"]["title"])
            old = next((p for p in left.values() if normalized(p["fields"]["title"]) == title), None)
            if old:
                matches[paper["key"]] = left.pop(old["key"])
    return [(matches.get(p["key"]), p) for p in after], list(left.values())


def paper_news(before: list[dict], after: list[dict]) -> dict[Path, str]:
    """Return {path: content} of the news entries to write for papers not seen before."""
    if not before:
        return {}
    today = datetime.date.today()
    entries = {}
    conferences: dict[tuple[str, str], list[dict]] = {}
    updated = []
    for old, paper in match_papers(before, after)[0]:
        fields = paper["fields"]
        # A paper from years ago that is registered late is not news.
        new = old is None and int(fields.get("year", "0")) >= today.year - 1
        if not fields["pubtype"].endswith("_journal"):
            # Not the booktitle, which bib-2 has in Japanese and in English.
            conference = (paper["key"].split(":")[-1].upper(), fields.get("year", ""))
            conferences.setdefault(conference, []).append(paper)
            if new and conference not in updated:
                updated.append(conference)
        elif new:
            title, journal = (re.sub(r"[{}]", "", fields.get(name, "")) for name in ("title", "journal"))
            published = any(fields.get(name) for name in ("doi", "volume", "pages"))
            status = "published in" if published else "accepted for publication in"
            path = NEWS / f"paper_{slug(paper['key'])}.md"
            if not path.exists():
                entries[path] = news_entry(
                    f'Our paper "{title}" has been {status} {journal}.',
                    f'Our paper _"{escape_markdown(title)}"_ has been {status} _{escape_markdown(journal)}_.',
                    today,
                )
    for conference in updated:
        group = conferences[conference]
        first = sum(bool(ME.search(p["fields"]["author"].split(" and ")[0])) for p in group)
        # Domestic conferences with only co-authored papers would flood the news.
        if not first and any(p["fields"]["pubtype"].startswith("domestic") for p in group):
            continue
        label = group[0]["key"].split(":")[-1]
        name = conference_name(label, group[0]["fields"].get("booktitle", ""))
        count = "1 paper" if len(group) == 1 else f"{len(group)} papers"
        note = "" if not first else " (first-authored)" if len(group) == 1 else f" ({first} first-authored)"
        text = f"We have {count} at {name}{note}."
        path = NEWS / f"conf_{slug(label)}.md"
        if path.exists():
            current = path.read_text(encoding="utf-8")
            pattern = rf"We have \d+ papers? at {re.escape(name)}(?: \([^)]*\))?\."
            content, found = re.subn(pattern, lambda _: text, current)
            if not found:
                print(f"注意: _news/{path.name} は書き換えられているので、件数は手で直してください: {text}")
            elif content != current:
                entries[path] = content
            continue
        # bib-2 only has the month, so a paper registered after the conference
        # gets the last day of that month.
        month = month_number(group[0]["fields"].get("month", "")) or 12
        year = int(conference[1])
        end = datetime.date(year, month, calendar.monthrange(year, month)[1])
        entries[path] = news_entry(text, escape_markdown(text), min(today, end))
    return entries


def conference_name(label: str, booktitle: str) -> str:
    """RSJ2026 -> RSJ 2026; the full name when the key has another form."""
    found = re.fullmatch(r"([A-Za-z]+)(20\d\d)", label)
    if not found:
        return re.sub(r"[{}]", "", booktitle)
    return f"{CONFERENCE_NAMES.get(found[1].upper(), found[1])} {found[2]}"


def slug(key: str) -> str:
    return re.sub(r"[^A-Za-z0-9]+", "_", key).strip("_")


def news_entry(title: str, text: str, date: datetime.date) -> str:
    return "\n".join(
        [
            "---",
            "layout: post",
            f"title: {yaml_scalar(title)}",
            f"date: {date.isoformat()}",
            "inline: true",
            "related_posts: false",
            "---",
            "",
            text,
            "",
        ]
    )


def escape_markdown(text: str) -> str:
    return re.sub(r"([_*`\[\]<>|])", r"\\\1", text)


def report(before: list[dict], after: list[dict]) -> list[dict]:
    """Print the differences and return the papers that would disappear."""
    pairs, removed = match_papers(before, after)
    for old, paper in pairs:
        if old is None:
            print(f"追加: {paper['fields']['year']} {paper['fields']['title']}")
            continue
        for name in BIB_FIELDS + EXTRA_FIELDS:
            a, b = old["fields"].get(name, ""), paper["fields"].get(name, "")
            if a != b:
                print(f"変更: {paper['key']} {name}: {a or '(なし)'} -> {b or '(なし)'}")
    return removed


def main() -> None:
    parser = argparse.ArgumentParser(description="bib-2 から papers.bib を生成します")
    parser.add_argument("--bib2", type=Path, default=Path(os.environ.get("BIB2_DIR", ROOT.parent / "bib-2")))
    parser.add_argument("--dry-run", action="store_true", help="変更点を表示するだけで、書き込まない")
    parser.add_argument("--arxiv", action="store_true", help="arXiv番号が空欄の論文を、題名でarXivに問い合わせる")
    parser.add_argument("--allow-remove", action="store_true", help="bib-2 から消えた論文を papers.bib からも消す")
    args = parser.parse_args()

    papers, prizes = load_bib2(args.bib2)
    commit = subprocess.run(
        ["git", "-C", str(args.bib2), "log", "-1", "--format=%cd", "--date=short"], capture_output=True, text=True
    )
    print(f"bib-2: {len(papers)}件(最終コミット {commit.stdout.strip() or '不明'})")

    known = {normalized(p["fields"]["title"]) for p in papers}
    for entry in parse_bib(read_bib(MANUAL), {}) if MANUAL.exists() else []:
        paper = to_paper(entry)
        if normalized(paper["fields"]["title"]) in known:
            print(f"注意: {paper['key']} は bib-2 に入りました。{MANUAL.name} から消せます")
        elif paper["fields"]["pubtype"].endswith("_conference") and not (
            re.search(rf":[A-Za-z]+{paper['fields'].get('year')}$", paper["key"])
            or paper["key"].split(":")[-1] in {p["key"].split(":")[-1] for p in papers}
        ):
            # The news entries count the papers of a conference by the end of the key.
            fail(f"{MANUAL.name} の {paper['key']}: 学会発表のキーは、末尾を「:IROS2026」のように学会名と年にしてください")
        else:
            papers.append(paper)

    keys = [p["key"] for p in papers]
    if len(keys) != len(set(keys)):
        fail(f"キーが重複しています: {sorted({k for k in keys if keys.count(k) > 1})}")
    before = load_papers()
    # Within the same month, keep the current order and put new papers first.
    position = {normalized(p["fields"]["title"]): i for i, p in enumerate(before)}
    papers.sort(key=lambda p: (order(p), position.get(normalized(p["fields"]["title"]), -1)))

    original = text = EXTRAS.read_text(encoding="utf-8")
    extras, ignored = load_extras(text)
    unknown = set(extras) - set(keys)
    if unknown:
        fail(f"{EXTRAS.name} のキーに対応する論文がありません: {', '.join(sorted(unknown))}")

    # Oldest first, because each new block is inserted at the top.
    for paper in reversed(papers):
        key, fields = paper["key"], paper["fields"]
        extra = check_extras(key, extras.get(key, {}))
        found: dict[str, str] = {}
        for prize in prizes:
            name = prize["fields"].get("howpublished", "")
            same = normalized(prize["fields"].get("title", "")) == normalized(fields["title"])
            if not name or not same or prize["key"] in ignored or normalized(name) in normalized(extra.get("award", "")):
                continue
            if extra.get("award"):
                print(f"受賞の追加候補: {key} <- {name}({prize['key']})")
            else:
                found["award"] = f"{found['award']}, {name}" if "award" in found else name
        if args.arxiv and "arxiv" not in extra and not JAPANESE.search(fields["title"]):
            arxiv = find_arxiv(fields["title"])
            if arxiv:
                found["arxiv"] = arxiv
            time.sleep(3)  # requested by the arXiv API terms of use
        # Domestic conference papers rarely have extras, so they get no blank block.
        if found or (key not in extras and fields["pubtype"] != "domestic_conference"):
            text = set_extra(text, paper, found)
            for name, value in found.items():
                print(f"自動入力: {key} {name}: {value}")
        fields.update({**extra, **found})
        if fields["pubtype"] not in GROUPS:
            fail(f"{key}: pubtype は {', '.join(GROUPS)} のどれかです: {fields['pubtype']}")
    hidden = {p["key"] for p in papers if "hide" in p["fields"]}
    papers = [p for p in papers if p["key"] not in hidden]
    papers.sort(key=order)  # again, as the extras may override year or month

    removed = report(before, papers)
    for paper in removed:
        print(f"削除: {paper['key']} {paper['fields']['title']}")
    if [p for p in removed if p["key"] not in hidden] and not args.allow_remove:
        fail("論文が消えるので中止しました。意図どおりなら --allow-remove を付けてください")

    news = paper_news(before, papers)
    for path in news:
        print(f"News {'を更新' if path.exists() else 'に追加'}: _news/{path.name}")

    output = render(papers)
    current = read_bib(PAPERS) if PAPERS.exists() else ""
    changed = [path.name for path, old, new in ((EXTRAS, original, text), (PAPERS, current, output)) if old != new]
    if not args.dry_run:
        EXTRAS.write_text(text, encoding="utf-8")
        PAPERS.write_text(output, encoding="utf-8")
        for path, content in news.items():
            path.write_text(content, encoding="utf-8")
    label = "更新予定" if args.dry_run else "更新"
    print(f"合計 {len(papers)}件 / {label}: {', '.join(changed) or 'なし'}")


if __name__ == "__main__":
    main()
