# Maintaining the GitHub profile

The root README is generated. Edit the sources below so your changes survive the next sync.

## Update the portfolio first

1. Update the public LaTeX source, BibTeX bibliography and reviewed PDF together in the [portfolio repository](https://github.com/StefanoGiacomelli/stefanogiacomelli.github.io/tree/main/data).
2. Wait for **Build portfolio and publish Pages** to succeed on main.
3. [Sync public profile](https://github.com/StefanoGiacomelli/StefanoGiacomelli/actions/workflows/sync-profile.yml) checks at minute 17 of each hour UTC. Run it manually to refresh sooner. Scheduled jobs may start late.

The workflow reads three files at the revision of the latest successful portfolio deployment. It never writes to the portfolio. It does not need a personal access token or a private CV checkout. It runs only code from this profile repository. The PDF link points to the published portfolio.

| Change | Edit |
| --- | --- |
| Skills, spoken languages and bibliography categories | Portfolio → data/main.tex |
| Publication metadata, author order and DOIs | Portfolio → data/publications.bib |
| Featured software, order, titles, summaries and research links | Portfolio → site/content/repositories.json |
| Roles, first-person bio, interests, contact links and email | [identity.json](identity.json) |
| Other software, resource overrides and PyPI package names | [projects.json](projects.json) |
| Category labels and badge artwork mappings | [skills.json](skills.json) |
| Logo dimensions | [icons.json](icons.json) |

Roles, bio and interests are editorial. Review them when your academic status changes. The biography accepts trusted inline HTML. New awards and jobs are not inferred from dates.

## Projects and publications

The public project's slug is its GitHub repository name. Keep the display title separate. Main projects inherit the portfolio's order. Adding an extra project to the portfolio automatically removes its duplicate from the secondary table. Add a new secondary entry with slug, title and en fields.

For additional resources, map a slug to Paper, Docs or Dataset in projects.json. Each value may be an HTTPS address or a BibTeX key. Portfolio paper and dataset links take priority. Packages map to public PyPI distribution names. Only secondary projects get README links.

The parser expects braced BibTeX fields, one per line, and the same category macros as the portfolio. Every cited key must appear exactly once. Missing keys, duplicate DOIs and unknown categories stop publication. A missing venue logo leaves the citation visible and emits a warning.

## Artwork

The two approved covers are in assets/banners. A picture element selects the appropriate version. The transparent affiliation and venue marks in assets/icons can have matching -dark.png variants. AIMI has transparent light and dark variants. The profile uses native GitHub layout and links.

Each skills.json entry lists an image stem, display width in pixels and a provenance category. Badge PNGs have a display height of 24 pixels. New skills without artwork get a neutral generated SVG and a workflow warning. To customize one, add its PNG to assets/badges and map the exact CV name in skills.json. A later sync removes the unused placeholder.

The mark, family and symbol labels distinguish a project icon, an ecosystem icon and a functional symbol. Artwork includes project logos and icons from [Devicon](https://github.com/devicons/devicon), [Simple Icons](https://github.com/simple-icons/simple-icons), [Dashboard Icons](https://github.com/homarr-labs/dashboard-icons), [Lobe Icons](https://github.com/lobehub/lobe-icons) and [Papirus](https://github.com/PapirusDevelopmentTeam/papirus-icon-theme). Project names and trademarks belong to their respective owners.

## Local build

Use Python 3.10 or later. No third-party Python packages are needed. From the profile root, with the portfolio checked out alongside it, run

```sh
python3 -m unittest discover -s profile
python3 profile/build.py ../stefanogiacomelli.github.io
python3 profile/build.py ../stefanogiacomelli.github.io --check
```

Add `--refresh` to the build command for an online refresh. Otherwise builds reuse [snapshot.json](snapshot.json). GitHub star and fork counts, stable PyPI versions and the [GitHub Readme Stats](https://github.com/anuraghazra/github-readme-stats) card each retain their previous verified values on a failed request. The card date records the last change in its displayed data. The local SVG is rebuilt from the numeric fields, rank and [template](card.svg).

Actions commits generated changes only. On failure check the Actions log and fix the source, then rerun the workflow. If a scheduled workflow is disabled, re-enable it from the Actions page. To roll back a change, revert the corresponding source commit before regenerating.
\nIf the public widget is unavailable, Actions checks the public counts through the GitHub GraphQL API. When these change, the card displays GH in place of the provider’s grade until the widget returns. The workflow uses its built-in repository token only with GitHub.\n