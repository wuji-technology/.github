#!/usr/bin/env python3
"""Update the Release Notes section of profile/README.md from the WUJI docs center.

Fetches the Mintlify markdown of https://docs.wuji.tech/docs/en/release-notes,
keeps the two most recent dated entries, and rewrites the block between the
`<!-- release-notes:start -->` / `<!-- release-notes:end -->` markers.

Summaries of dates already in the README are preserved as written. Summaries
for new dates are composed from the bold lead-ins of their "Release Highlights"
bullets. Pass --refresh to regenerate all summaries from the docs source.
"""

from __future__ import annotations

import argparse
import html
import re
import sys
import urllib.request
from pathlib import Path

DOCS_RELEASE_NOTES_MD = "https://docs.wuji.tech/docs/en/release-notes.md"
REPO_ROOT = Path(__file__).resolve().parent.parent
README = REPO_ROOT / "profile" / "README.md"
MAX_ENTRIES = 2

START_MARKER = "<!-- release-notes:start -->"
END_MARKER = "<!-- release-notes:end -->"

ENTRY_TEMPLATE = (
    '<sub><picture><source media="(prefers-color-scheme: dark)" '
    'srcset="../images/wuji-icon-date-light.svg"><img '
    'src="../images/wuji-icon-date-dark.svg" width="14" height="14" alt="">'
    "</picture>&nbsp;&nbsp;<strong>{date}</strong><br>{summary}</sub>"
)

# Words that keep their capital letter when they lead a highlight bullet
# after it is turned into a mid-sentence summary fragment.
PROPER_NOUNS = {
    "WUJI",
    "Wuji",
    "Hand",
    "Glove",
    "SDK",
    "CLI",
    "API",
    "ROS",
    "ROS2",
    "Sim",
    "Description",
    "TopoRetarget",
    "MJLab",
    "Isaac",
    "Lab",
    "URDF",
    "MJCF",
    "USD",
    "EMF",
    "IMU",
    "USB",
    "Python",
}


def fetch_markdown(url: str) -> str:
    req = urllib.request.Request(
        url, headers={"User-Agent": "wuji-github-profile-release-notes-updater"}
    )
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            return resp.read().decode("utf-8")
    except Exception as exc:  # e.g. missing CA bundle in a local Python install
        import subprocess

        print(f"urllib failed ({exc}); falling back to curl", file=sys.stderr)
        result = subprocess.run(
            ["curl", "-fsSL", "--max-time", "60", url],
            capture_output=True,
            check=True,
        )
        return result.stdout.decode("utf-8")


def clean_inline(text: str) -> str:
    """Strip markdown links/formatting from an inline fragment."""
    text = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", text)
    text = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", text)
    text = re.sub(r"\\([\\`*_{}\[\]()#+\-.!])", r"\1", text)
    text = text.replace("**", "").replace("`", "")
    return re.sub(r"\s+", " ", text).strip()


def split_entries(md: str) -> list[tuple[str, str]]:
    """Return [(YYYY-MM-DD, section_markdown), ...] newest first."""
    heads = list(re.finditer(r"^\*\*(\d{4}-\d{2}-\d{2})\*\*\s*$", md, re.M))
    entries = []
    for i, m in enumerate(heads):
        end = heads[i + 1].start() if i + 1 < len(heads) else len(md)
        entries.append((m.group(1), md[m.end() : end]))
    entries.sort(key=lambda e: e[0], reverse=True)
    return entries


def extract_highlights(section: str) -> str:
    """Markdown body of the Release Highlights subsection, or ''."""
    lines = section.splitlines()
    start = None
    for i, line in enumerate(lines):
        if line.strip() == "**Release Highlights**":
            start = i + 1
            break
    if start is None:
        return ""
    out = []
    for line in lines[start:]:
        if re.match(r"^\*\*.*\*\*\s*$", line):  # next bold heading at col 0
            break
        out.append(line)
    return "\n".join(out)


class Bullet:
    def __init__(self, indent: int, text: str) -> None:
        self.indent = indent
        self.text = text
        self.children: list[Bullet] = []


def bullet_tree(body: str) -> list[Bullet]:
    roots: list[Bullet] = []
    stack: list[Bullet] = []
    for line in body.splitlines():
        m = re.match(r"^(\s*)[*+-]\s+(.*)$", line)
        if not m:
            continue
        node = Bullet(len(m.group(1)), m.group(2))
        while stack and stack[-1].indent >= node.indent:
            stack.pop()
        if stack:
            stack[-1].children.append(node)
        else:
            roots.append(node)
        stack.append(node)
    return roots


def leaves(nodes: list[Bullet]) -> list[Bullet]:
    out: list[Bullet] = []
    for n in nodes:
        if n.children:
            out.extend(leaves(n.children))
        else:
            out.append(n)
    return out


def lead_in(text: str) -> str:
    m = re.match(r"^\*\*(.+?)\*\*", text.strip())
    raw = m.group(1) if m else text
    raw = clean_inline(raw)
    raw = raw.rstrip(":：.;,")
    return raw.strip()


def lowercase_lead(text: str) -> str:
    if not text:
        return text
    first = re.split(r"\s+", text, maxsplit=1)[0].strip(".,:;()")
    if first in PROPER_NOUNS or (first.isupper() and len(first) > 1):
        return text
    return text[0].lower() + text[1:]


def summarize(section: str) -> str:
    leaves_ = leaves(bullet_tree(extract_highlights(section)))
    fragments = [lowercase_lead(lead_in(n.text)) for n in leaves_]
    fragments = [f for f in fragments if f]
    if not fragments:
        return ""
    if len(fragments) == 1:
        summary = fragments[0]
    elif len(fragments) == 2:
        summary = f"{fragments[0]} and {fragments[1]}"
    else:
        summary = ", ".join(fragments[:-1]) + ", and " + fragments[-1]
    summary = html.escape(summary, quote=False)
    return summary[0].upper() + summary[1:]


def existing_summaries(block: str) -> dict[str, str]:
    out = {}
    for m in re.finditer(
        r"<strong>(\d{4}-\d{2}-\d{2})</strong><br>(.*?)</sub>", block, re.S
    ):
        out[m.group(1)] = m.group(2).strip()
    return out


def render(entries: list[tuple[str, str]]) -> str:
    return "\n\n".join(
        ENTRY_TEMPLATE.format(date=d, summary=s) for d, s in entries
    )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--refresh",
        action="store_true",
        help="regenerate summaries for dates already in the README",
    )
    parser.add_argument(
        "--dry-run", action="store_true", help="print the result without writing"
    )
    args = parser.parse_args()

    readme = README.read_text(encoding="utf-8")
    if START_MARKER not in readme or END_MARKER not in readme:
        print(
            f"error: markers {START_MARKER} / {END_MARKER} not found in {README}",
            file=sys.stderr,
        )
        return 1

    pre, rest = readme.split(START_MARKER, 1)
    block, post = rest.split(END_MARKER, 1)
    keep = {} if args.refresh else existing_summaries(block)

    md = fetch_markdown(DOCS_RELEASE_NOTES_MD)
    entries = split_entries(md)[:MAX_ENTRIES]
    if not entries:
        print("error: no dated entries found in docs release notes", file=sys.stderr)
        return 1

    rendered = []
    for date, section in entries:
        summary = keep.get(date) or summarize(section)
        if not summary:
            print(
                f"warning: no Release Highlights found for {date}", file=sys.stderr
            )
            continue
        rendered.append((date, summary))

    new_block = "\n" + render(rendered) + "\n"
    new_readme = pre + START_MARKER + new_block + END_MARKER + post

    if args.dry_run:
        print(new_block)
        return 0

    if new_readme != readme:
        README.write_text(new_readme, encoding="utf-8")
        dates = ", ".join(d for d, _ in rendered)
        print(f"updated {README} with entries: {dates}")
    else:
        print("release notes already up to date")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
