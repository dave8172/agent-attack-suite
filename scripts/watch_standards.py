"""Standards watch: has any standard this suite maps to moved on?

Reads the `watch` list in each standards/*.json file and checks a stable
source (a GitHub repo) for a new edition or release. It changes nothing.
A value listed in `known` has been reviewed and decided; anything else is
reported. docs/MAINTENANCE.md says what to do with a report.

    python3 scripts/watch_standards.py            # Markdown report, exit 0
    python3 scripts/watch_standards.py --check    # exit 1 if anything is new

Set GITHUB_TOKEN to raise GitHub's rate limit (the scheduled workflow does).
Standard library only.
"""
import base64
import json
import os
import re
import sys
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
STD = os.path.join(ROOT, "standards")


def gh(path):
    req = urllib.request.Request("https://api.github.com/" + path,
                                 headers={"Accept": "application/vnd.github+json",
                                          "User-Agent": "agent-attack-suite-standards-watch"})
    token = os.environ.get("GITHUB_TOKEN")
    if token:
        req.add_header("Authorization", "Bearer " + token)
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


def seen(w):
    """The values the source shows now."""
    if w["kind"] == "github_dirs":
        return sorted(e["name"] for e in gh(f"repos/{w['repo']}/contents")
                      if e["type"] == "dir" and re.match(w["pattern"], e["name"]))
    if w["kind"] == "github_json_field":
        blob = gh(f"repos/{w['repo']}/contents/{w['path']}")
        return [json.loads(base64.b64decode(blob["content"]))[w["field"]]]
    if w["kind"] == "github_latest_release":
        return [gh(f"repos/{w['repo']}/releases/latest")["tag_name"]]
    raise ValueError(f"unknown watch kind {w['kind']}")


def main():
    rows, new = [], []
    for name in sorted(os.listdir(STD)):
        if not name.endswith(".json") or name == "mappings.json":
            continue
        s = json.load(open(os.path.join(STD, name), encoding="utf-8"))
        for w in s.get("watch", []):
            where = f"github.com/{w['repo']}" + (f"/{w['path']}" if "path" in w else "")
            label = s["name"] if s["version"] in s["name"] else f"{s['name']} {s['version']}"
            try:
                values = seen(w)
            except Exception as e:  # a source we cannot read is reported, never silently passed
                rows.append(f"| {label} | {where} | could not check: {e} | – |")
                new.append(s["id"])
                continue
            unknown = [v for v in values if v not in w["known"]]
            rows.append(f"| {label} | {where} | {', '.join(values)} | "
                        + (f"**new: {', '.join(unknown)}** ({w['means']})" if unknown else "nothing new") + " |")
            if unknown:
                new.append(s["id"])
    print("| Pinned standard | Source | Seen now | Result |\n|---|---|---|---|")
    print("\n".join(rows))
    print()
    print("Something new: review it as docs/MAINTENANCE.md says, then add the value to `known` "
          "in that standard's `watch` block with the decision." if new else "Nothing new.")
    if "--check" in sys.argv and new:
        sys.exit(1)


if __name__ == "__main__":
    main()
