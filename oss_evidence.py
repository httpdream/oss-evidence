"""Generate a reproducible public GitHub activity brief."""
import argparse
import json
import re
import sys
from datetime import UTC, datetime, timedelta
from urllib.error import URLError
from urllib.parse import quote, urlencode
from urllib.request import Request, urlopen

API = "https://api.github.com"
FORM = "https://openai.com/form/codex-for-oss/"
USER = r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,37}[A-Za-z0-9])?"


def repository(value):
    name = value.removeprefix("https://github.com/").rstrip("/")
    if not re.fullmatch(USER + r"/[A-Za-z0-9_.-]{1,100}", name) or name.split("/")[1] in (".", ".."):
        raise ValueError("Expected OWNER/REPO or https://github.com/OWNER/REPO")
    return name


def fetch(url):
    request = Request(url, headers={"User-Agent": "oss-evidence/0.1",
                                    "Accept": "application/vnd.github+json"})
    with urlopen(request, timeout=20) as response:
        return json.load(response)


def timestamp(value):
    return value.astimezone(UTC).isoformat(timespec="seconds").replace("+00:00", "Z")


def collect(name, maintainer=None, days=90, *, get=fetch, now=None):
    name = repository(name)
    if maintainer and not re.fullmatch(USER, maintainer):
        raise ValueError("Invalid GitHub username")
    if not 1 <= days <= 365:
        raise ValueError("Choose a window between 1 and 365 days")
    end = now or datetime.now(UTC)
    start, stop = timestamp(end - timedelta(days=days)), timestamp(end)
    root = f"{API}/repos/{name}"
    meta = get(root)
    if meta["private"] or meta["full_name"].lower() != name.lower():
        raise ValueError("Use the current name of a public repository")
    web = f"https://github.com/{name}"
    metrics = {}

    def add(label, value, source, examples=None):
        metrics[label] = dict(value=value, source=source, examples=examples or [])

    add("Stars", meta["stargazers_count"], web + "/stargazers")
    add("Forks", meta["forks_count"], web + "/forks")
    license_id = (meta.get("license") or {}).get("spdx_id")
    add("License", license_id if license_id != "NOASSERTION" else None, root)
    files = {item["name"].lower() for item in get(root + "/contents")}
    for doc in ("README", "CONTRIBUTING", "SECURITY"):
        add(doc + " at root", any(f.split(".")[0] == doc.lower() for f in files), web)

    def pages(path, params):
        for page in range(1, 101):
            url = root + path + "?" + urlencode(dict(params, per_page=100, page=page))
            rows = get(url)
            yield from rows
            if len(rows) < 100:
                return
        raise ValueError(f"{path} reached the pagination limit. No partial total was used.")

    params = dict(since=start, until=stop)
    commits = list(pages("/commits", params))
    add("Default-branch commits", len(commits), root + "/commits?" + urlencode(params),
        [web + "/commit/" + row["sha"] for row in commits[:3]])
    releases = [row for row in pages("/releases", {})
                if not row["draft"] and not row["prerelease"]
                and row["published_at"] and start <= row["published_at"] <= stop]
    add("Stable releases", len(releases), web + "/releases",
        [web + "/releases/tag/" + quote(row["tag_name"], safe="") for row in releases[:3]])

    def search(label, terms):
        query = f"repo:{name} {terms}:{start}..{stop}"
        result = get(API + "/search/issues?" + urlencode({"q": query, "per_page": 3}))
        if result["incomplete_results"]:
            raise ValueError(f"GitHub returned an incomplete search for {label}. Retry later.")
        source = "https://github.com/search?" + urlencode({"q": query, "type": "issues" if "is:issue" in terms else "pullrequests"})
        add(label, result["total_count"], source, [
            web + ("/issues/" if "is:issue" in terms else "/pull/") + str(int(row["number"]))
            for row in result["items"]])

    search("Merged PRs", "is:pr is:merged merged")
    search("Closed issues", "is:issue is:closed closed")
    if maintainer:
        get(API + "/users/" + maintainer)
        search("Merged PRs authored by @" + maintainer, f"is:pr is:merged author:{maintainer} merged")
        search("Merged PRs reviewed by @" + maintainer, f"is:pr is:merged reviewed-by:{maintainer} merged")
    return dict(repository=name, maintainer=maintainer, start=start, end=stop, days=days,
                fork=meta["fork"], archived=meta["archived"], metrics=metrics)


def markdown(data):
    name, metrics = data["repository"], data["metrics"]
    lines = [f"# [{name}](https://github.com/{name})", "",
             f"Activity from {data['start']} through {data['end']} (UTC).",
             "Stars, forks and repository files are a snapshot at collection time.", "",
             "| Evidence | Value | Source | Examples |", "|---|---:|---|---|"]
    for label, item in metrics.items():
        value = item["value"]
        if value is None:
            value = "Unverified"
        elif isinstance(value, bool):
            value = "Found" if value else "Not found"
        examples = " ".join(f"[{i}](<{url}>)" for i, url in enumerate(item["examples"], 1))
        lines.append(f"| {label} | {value} | [Verify]({item['source']}) | {examples} |")
    lines += ["", "## Before applying", ""]
    if data["fork"]:
        lines.append("- Fork detected. Explain your independent maintenance work.")
    if data["archived"]:
        lines.append("- Archived repository. Check whether maintenance is still active.")
    if not metrics["License"]["value"]:
        lines.append("- Confirm that the license permits open-source redistribution.")
    user = data["maintainer"]
    if user and not any(v["value"] for k, v in metrics.items() if "@" in k):
        lines.append("- No matching merged PRs for this handle. Verify your role with other public links.")
    lines += ["- Confirm your primary or core role. PR activity alone cannot prove permissions.",
              "- Check the public profile, install steps, issue tracker and release notes.",
              "- Add adoption evidence only when a public source supports it.", "",
              "## Editable notes", "", f"GitHub username: {user or '[handle]'}",
              f"Repository: https://github.com/{name}", "Role: [primary or core]", ""]
    def number(key):
        return metrics[key]["value"]
    draft = (f"{name} helps [users] [task]. It has {number('Stars')} stars and {number('Forks')} forks. "
             f"In the last {data['days']} days the project recorded {number('Default-branch commits')} "
             f"default-branch commits, {number('Merged PRs')} merged PRs and "
             f"{number('Stable releases')} stable releases. I maintain [area and evidence link].")
    lines += [f"### Project and role ({len(draft)} characters)", "", draft, "",
              "### Proposed use of Codex", "",
              "I would use Codex to check pull requests for [specific risk] and suggest regression tests. "
              "I would review the findings before merging.", "",
              "### Next steps", "", "Over the next 90 days I plan to [milestone] and [milestone]. "
              "The current bottleneck is [constraint]. Roadmap: [link].", "",
              f"Replace all placeholders and check the [current form]({FORM}) before submitting manually.",
              "These notes are optional prompts. No eligibility assessment or submission was made."]
    return "\n".join(lines) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repo", help="OWNER/REPO or GitHub URL")
    parser.add_argument("--maintainer", help="public GitHub username")
    parser.add_argument("--days", type=int, default=90)
    parser.add_argument("--json", action="store_true", help="write structured evidence instead of Markdown")
    args = parser.parse_args()
    try:
        data = collect(args.repo, args.maintainer, args.days)
        print(json.dumps(data, indent=2) if args.json else markdown(data), end="\n" if args.json else "")
    except (URLError, OSError, ValueError, KeyError, TypeError) as exc:
        sys.exit(f"Cannot build evidence: {exc}. Check public access and GitHub rate limits.")


if __name__ == "__main__":
    main()
