# oss-evidence

Turn a public GitHub repository into a **source-linked maintainer brief** for grant applications, project updates or [Codex for Open Source](https://openai.com/form/codex-for-oss/). Separate project activity from an individual contributor's work. Review the evidence before writing about impact.

Python 3.11+ · MIT · No runtime dependencies · No GitHub token or AI account required

## Try it

From a checkout, run:

```sh
python3 oss_evidence.py pallets/click --days 30
python3 oss_evidence.py httpdream/oss-evidence --maintainer httpdream > brief.md
```

Or install the CLI from the checkout in a virtual environment:

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install .
oss-evidence https://github.com/pallets/click --json > brief.json
```

The default window is 90 days. Choose 1–365 days with `--days`. Output goes to stdout. Check the exit status before using a redirected file.

## What you get

Markdown includes a table of source links, up to three examples per activity metric, repository checks and editable English notes. JSON contains the evidence, interval and URLs for downstream tools.

Example excerpt using fictional fixture data:

| Evidence | Value | How to verify |
|---|---:|---|
| Default-branch commits | 101 | Follow the dated commits API link through every page |
| Stable releases | 1 | Check publication dates on GitHub Releases |
| Merged PRs | 1 | Open the dated search and inspect the linked PR |
| Merged PRs reviewed by @dev | 0 | Check the reviewer filter before claiming credit |

A maintainer can use these links to document a role, add evidence of adoption, identify one review task and describe the next milestone. Replace every bracketed field. Copy only the answers requested on the current form. Enter personal details there directly.

## How to read the results

- Stars, forks, license and root documentation are current snapshots. Files under `.github/` or `docs/` are outside the root check. A detected file says nothing about its quality.
- Commits use the default branch and GitHub's since/until filters. Stable releases exclude drafts and prereleases. Tags alone do not qualify.
- PRs use merge dates. Issues must currently be closed and match the closure window. The optional author and reviewer searches select PRs merged in the window, even if a review happened earlier. These sets can overlap. GitHub search indexing can lag.
- Anonymous API limits apply. A failed or incomplete search or a pagination cap stops generation. Try a shorter window for large commit histories. Reopening a source later can show changed results.
- The CLI does not infer permissions, adoption, downloads, hours saved or eligibility. It sends the supplied repository and handle to GitHub, never submits applications and never requests personal details. Use only public identifiers.

## Project

See [contributing](CONTRIBUTING.md), [security](SECURITY.md) and [license](LICENSE). Inspired by [Sammy Capital's application checklist](https://x.com/sammy_capital/status/2132195784456331573) and [GitHub Pulse](https://docs.github.com/en/repositories/viewing-activity-and-data-for-your-repository/using-pulse-to-view-a-summary-of-repository-activity). Independent community project, unaffiliated with GitHub or OpenAI.
