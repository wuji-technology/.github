# Repository Rules

## Release Notes (`profile/README.md`)

- The Release Notes section shows **only the latest two** dated entries from the WUJI docs center (`https://docs.wuji.tech/docs/en/release-notes`).
- Never hand-edit the entries between `<!-- release-notes:start -->` and `<!-- release-notes:end -->`. Update them by running:

  ```bash
  python3 scripts/update_release_notes.py
  ```

  The script fetches `https://docs.wuji.tech/docs/en/release-notes.md` (the Mintlify markdown endpoint of the docs page), takes the two most recent `YYYY-MM-DD` sections, and rewrites the marked block.
- The script keeps the existing summary for dates already in the README and generates summaries for new dates from the bold lead-ins of each entry's **Release Highlights** bullets. To regenerate every summary from the docs source (for example after a docs wording fix), run `python3 scripts/update_release_notes.py --refresh`.
- Keep the `Release Notes` pill below `<!-- release-notes:end -->` pointing to `https://docs.wuji.tech/docs/en/release-notes`.
- When updating the section, verify the two dates are the newest on the docs page and that the README still renders correctly (the entries use `<sub>` + `<picture>` markup, one blank line between entries).
- If the docs page structure changes and the script cannot find dated entries or highlights, fix `scripts/update_release_notes.py` rather than pasting entries by hand.
