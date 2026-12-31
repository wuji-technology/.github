#!/usr/bin/env python3
"""Sync the three What's New entries from the English WUJI docs homepage.

Use --source with a docs homepage URL or a local site/en/index.mdx.
The public README always links to docs.wuji.tech, including for local previews.
"""

from __future__ import annotations

import argparse
import datetime
import html
import json
import re
import ssl
import subprocess
import sys
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
README = ROOT / "profile/README.md"
IMAGES = ROOT / "images/updates"
DOCS = "https://docs.wuji.tech/en"
START = "<!-- release-notes:start -->"
END = "<!-- release-notes:end -->"


def read_source(source: str) -> str:
    if not source.startswith(("http://", "https://")):
        return Path(source).read_text(encoding="utf-8")
    req = urllib.request.Request(source, headers={"User-Agent": "wuji-github-profile"})
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            return resp.read().decode("utf-8")
    except urllib.error.URLError as exc:
        if not isinstance(exc.reason, ssl.SSLCertVerificationError) or not source.startswith("https://"):
            raise
        # Some Python installations do not use the macOS trust store.
        # The system curl verifies TLS for both the request and redirects.
        cmd = ["curl", "-q", "-fsSL", "--proto", "=https", "--max-time", "30", source]
        return subprocess.check_output(cmd).decode("utf-8")


def home_data(page: str) -> dict:
    """Read HomeUpdates data from MDX or serialized Mintlify HTML without executing JS."""
    decoder = json.JSONDecoder()
    mdx = re.search(r'<HomeUpdates\b[^>]*?\bdata\s*=\s*\{\s*(?=\{)', page)
    if mdx:
        return decoder.raw_decode(page[mdx.end():])[0]

    # Production uses a Mintlify manifest. Local previews stream JSON chunks.
    scripts = []
    manifest = re.search(r'<template\s+data-mint="manifest"[^>]*>\s*', page)
    if manifest:
        meta = decoder.raw_decode(page[manifest.end():])[0]
        scripts.append(meta["page"]["mdx"]["mdxSource"]["compiledSource"])
    for chunk in re.finditer(r'self\.__next_f\.push\(\[1,\s*(?=")', page):
        scripts.append(decoder.raw_decode(page[chunk.end():])[0])
    for code in scripts:
        call = re.search(r'\bHomeUpdates,\s*\{language:`en`,\s*data:', code)
        if call:
            literal = code[call.end():]
            # The MDX compiler uses backticks for string values.
            literal = re.sub(r'`([^`]*)`', lambda m: json.dumps(m[1]), literal)
            return decoder.raw_decode(literal)[0]
    raise ValueError("No English HomeUpdates data found. Use --source site/en/index.mdx.")


def date_stamp(date: str, index: int, compact: bool) -> str:
    """The wide date floats beside the copy. A compact date occupies just one line."""
    height, y = (20, 10) if compact else (182 if index == 2 else 208, 35)
    top = y if index == 0 or compact else 0
    bottom = y if index == 2 or compact else height
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="144" height="{height}">
<title>{date}</title>
<style>text{{fill:#41464c}}path{{stroke:#d1d9e0}}@media(prefers-color-scheme:dark){{text{{fill:#c9d1d9}}path{{stroke:#3d444d}}}}</style>
<path d="M.5 {top}V{bottom}M0 {y}.5h11" fill="none"/>
<text x="20" y="{y+4}" font-family="-apple-system,BlinkMacSystemFont,Arial,sans-serif" font-size="12">{date}</text>
</svg>
'''


def badge(key: str, label: str) -> str:
    if not re.fullmatch("[a-z0-9-]+", key):
        raise ValueError("Invalid product ID")
    escaped = html.escape(label)
    icon = IMAGES / f"{key}.svg"
    if icon.is_file() and f"<title>{escaped}</title>" in icon.read_text(encoding="utf-8"):
        return f'<img src="../images/updates/{key}.svg" height="20" alt="{escaped}">'
    return f"<code>{escaped}</code>"


def single_date_updates(view: dict, previous: str, archive: str) -> tuple[str, dict[str, str]]:
    """Keep existing dated summaries when the live homepage lists one release."""
    dates = re.findall(r"(?m)^\*\*(\d{4}-\d{2}-\d{2})\*\*\s*$", archive)[:3]
    if len(dates) != 3 or dates != sorted(set(dates), reverse=True):
        raise ValueError("Expected three distinct release dates in the archive")
    if view["date"] != dates[0] or view["href"] != f"/en/release-notes#{dates[0]}":
        raise ValueError("Homepage and release archive disagree on the latest date")

    # Reuse only rows previously generated inside the README markers.
    separator = '<br clear="all">'
    rows = {}
    for part in previous.split(separator):
        row = part.strip()
        match = re.match(r'<a href="https://docs\.wuji\.tech/en/release-notes#([0-9-]+)"', row)
        if match:
            rows[match[1]] = row
    if not all(date in rows for date in dates[1:]):
        raise ValueError("Missing release history. Use --source with the three-entry homepage.")
    if dates[0] not in rows:
        # The live view's first highlight is the lead story for a new date.
        if not view["items"]:
            raise ValueError("No highlights on the homepage")
        item = view["items"][0]
        title = html.escape(item["title"].strip())
        summary = html.escape(item["description"].strip())
        label = html.escape(item["eyebrow"].strip())
        if not title or not summary or not label:
            raise ValueError("Incomplete release highlight")
        rows[dates[0]] = release_row(dates[0], title, summary, f"<code>{label}</code>")
    return release_block(dates, [rows[date] for date in dates])


def release_row(date: str, title: str, text: str, labels: str) -> str:
    link = f'{DOCS}/release-notes#{date}'
    return (
        f'<a href="{link}" title="{date} · {title}"><picture>'
        f'<source media="(max-width: 790px)" srcset="../images/updates/{date}-small.svg">'
        f'<img align="left" src="../images/updates/{date}.svg" alt="{date}">'
        f'</picture></a>\n<h4>{title}</h4>\n'
        f'<p>{text}</p>\n<p>{labels}</p>'
    )


def release_block(dates: list[str], rows: list[str]) -> tuple[str, dict[str, str]]:
    assets = {}
    for i, date in enumerate(dates):
        datetime.date.fromisoformat(date)
        for suffix in ("", "-small"):
            assets[f"{date}{suffix}.svg"] = date_stamp(date, i, bool(suffix))
    separator = '\n<br clear="all">\n'
    return '<div>' + separator + separator.join(rows) + separator + '</div>', assets


def render(data: dict) -> tuple[str, dict[str, str]]:
    entries = data["entries"][:3]
    dates = [datetime.date.fromisoformat(e["date"]) for e in entries]
    if len(dates) != 3 or dates != sorted(set(dates), reverse=True):
        raise ValueError("Expected three distinct releases in reverse date order")
    rows = []
    for i, entry in enumerate(entries):
        date = dates[i].isoformat()
        if entry["href"] != f"/en/release-notes#{date}":
            raise ValueError(f"Unexpected link for {date}")
        title = html.escape(entry["title"].strip())
        text = html.escape(entry["summary"].strip())
        if not title or not text or not entry["productIds"]:
            raise ValueError(f"Incomplete homepage entry for {date}")
        ids = entry["productIds"]
        names = [data["products"][key]["label"] for key in ids]
        if len(ids) == 8:
            # Pair the chips so that a narrow display can wrap them two at a time.
            pairs = [badge("--".join(ids[j:j+2]), " · ".join(names[j:j+2]))
                     for j in range(0, 8, 2)]
            labels = " ".join(pairs[:2]) + "<br>" + " ".join(pairs[2:])
        else:
            labels = " ".join(badge(k, name) for k, name in zip(ids, names))
        rows.append(release_row(date, title, text, labels))
    return release_block([date.isoformat() for date in dates], rows)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", default=DOCS, help="English homepage URL or index.mdx")
    parser.add_argument("--refresh", action="store_true", help="Compatibility flag. Single-date feeds preserve existing summaries.")
    parser.add_argument("--dry-run", action="store_true", help="Print the block without writing files")
    args = parser.parse_args()
    original = README.read_text(encoding="utf-8")
    if original.count(START) != 1 or original.count(END) != 1 or original.index(END) < original.index(START):
        raise ValueError("Expected one pair of release-notes markers in profile/README.md")
    data = home_data(read_source(args.source))
    if "entries" in data:
        content, assets = render(data)
    else:
        previous = original.split(START, 1)[1].split(END, 1)[0]
        archive = read_source(f"{DOCS}/release-notes.md")
        content, assets = single_date_updates(data["views"]["all"], previous, archive)
    updated = original.split(START)[0] + START + "\n" + content + "\n" + END + original.split(END)[1]
    if args.dry_run:
        print(content)
        return 0
    IMAGES.mkdir(parents=True, exist_ok=True)
    for name, text in assets.items():
        path = IMAGES / name
        if not path.exists() or path.read_text(encoding="utf-8") != text:
            path.write_text(text, encoding="utf-8")
    if updated != original:
        README.write_text(updated, encoding="utf-8")
    print("Synchronized three homepage updates")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, KeyError, TypeError, ValueError, subprocess.CalledProcessError) as exc:
        sys.exit(f"Cannot sync What's New: {exc}")
