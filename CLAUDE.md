# Repository Rules

## What’s New in `profile/README.md`

Keep the three most recent dated entries in sync with the [English WUJI documentation homepage](https://docs.wuji.tech/en). When the homepage lists three dates, it supplies the titles, summaries, product labels and release links. When it shows highlights for one date, the script checks the latest three dates in the public release archive, preserves existing summaries and uses the lead highlight for a new date. If history is missing or the sources disagree, it stops without writing.

1. Run `python3 scripts/update_release_notes.py --dry-run` to preview the generated block.
2. Run `python3 scripts/update_release_notes.py` to refresh the content between `<!-- release-notes:start -->` and `<!-- release-notes:end -->` and the date images under `images/updates/`.
3. Check the three dates, their order and the links against the homepage. Review the README and any changed SVG files together.

To use a local copy of the English homepage, pass `--source /path/to/site/en/index.mdx` or the local preview URL. Links in the generated block should still lead to the public documentation.

Keep the “View all release notes” link in the heading outside the generated block. If the homepage data changes format, update the script instead of editing generated entries by hand.
