import json
import os
import re
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone

USER = os.environ.get("GH_USER", "hamzatufai")
TOKEN = os.environ.get("GITHUB_TOKEN", "")
API = "https://api.github.com"
README = "README.md"

HEADERS = {
    "Accept": "application/vnd.github+json",
    "User-Agent": "profile-stats-updater",
}
if TOKEN:
    HEADERS["Authorization"] = f"Bearer {TOKEN}"


def get(url):
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.loads(resp.read().decode("utf-8"))


def fetch_repos():
    repos, page = [], 1
    while True:
        batch = get(f"{API}/users/{USER}/repos?per_page=100&page={page}&type=owner&sort=pushed")
        if not batch:
            break
        repos.extend(batch)
        if len(batch) < 100:
            break
        page += 1
    return repos


def count_commits(since_date):
    query = f"author:{USER} committer-date:>={since_date}"
    url = f"{API}/search/commits?q={urllib.parse.quote(query)}&per_page=1"
    return get(url)["total_count"]


def build_block(repos):
    own = [r for r in repos if not r["fork"]]
    total_stars = sum(r["stargazers_count"] for r in own)

    langs = {}
    for r in own:
        if r["language"]:
            langs[r["language"]] = langs.get(r["language"], 0) + 1
    top_langs = sorted(langs.items(), key=lambda kv: -kv[1])[:5]
    lang_text = ", ".join(f"{name} ({count})" for name, count in top_langs) or "N/A"

    latest = max(own, key=lambda r: r["pushed_at"]) if own else None
    now = datetime.now(timezone.utc)
    commits_30 = count_commits((now - timedelta(days=30)).strftime("%Y-%m-%d"))
    commits_365 = count_commits((now - timedelta(days=365)).strftime("%Y-%m-%d"))

    updated = now.strftime("%Y-%m-%d %H:%M UTC")

    lines = [
        "| Metric | Value |",
        "|---|---|",
        f"| 📦 Public repositories | {len(own)} |",
        f"| ⭐ Total stars earned | {total_stars} |",
        f"| 🔨 Commits (last 30 days) | {commits_30} |",
        f"| 📈 Commits (last 365 days) | {commits_365} |",
        f"| 💻 Top languages | {lang_text} |",
        f"| 🕒 Latest active repo | "
        f"{'[' + latest['name'] + '](' + latest['html_url'] + ')' if latest else 'N/A'} |",
        "",
        f"<sub>Auto-updated by GitHub Actions on {updated}</sub>",
    ]
    return "\n".join(lines)


def update_readme(block):
    with open(README, "r", encoding="utf-8") as f:
        text = f.read()

    new_text = re.sub(
        r"<!--START_SECTION:stats-->.*?<!--END_SECTION:stats-->",
        f"<!--START_SECTION:stats-->\n{block}\n<!--END_SECTION:stats-->",
        text,
        flags=re.S,
    )

    with open(README, "w", encoding="utf-8") as f:
        f.write(new_text)


if __name__ == "__main__":
    repos = fetch_repos()
    block = build_block(repos)
    update_readme(block)
    print("README stats updated.")
