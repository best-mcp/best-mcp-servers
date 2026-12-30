#!/usr/bin/env python3
"""Guardrails for the daily list sync.

Run after scripts/update.py and before committing. Exits non-zero, so the
workflow stops without committing, if the regenerated lists look broken:
missing README markers, wrong top/latest counts, too few categories, banned
MIOU slugs, a removed badge line, deleted files, or a suspiciously large
diff. A failed day leaves yesterday's good lists in place.
"""
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MIN_CATEGORIES = 40
TOP_COUNT = 25
LATEST_COUNT = 15
BANNED_SLUGS = ("qduijvh04", "kendallwashington77")
BADGES = (
    "glama.ai/mcp/connectors/io.github.best-mcp/directory/badges/score.svg",
    "bestmcp.it/badge/listed.svg",
    "lobehub.com/badge/mcp/best-mcp-best-mcp-servers",
    "mcp-index.tensorblock.co/v1/servers/"
    "github-best-mcp-best-mcp-servers-940daa16/badge.svg",
)
errors = []


def check(condition, message):
    if not condition:
        errors.append(message)


readme = (ROOT / "README.md").read_text(encoding="utf-8")
check(len(readme) > 10000, "README.md is suspiciously small")

sections = {}
for name in ("top", "latest", "categories"):
    start = f"<!-- {name}:start -->"
    end = f"<!-- {name}:end -->"
    check(readme.count(start) == 1, f"README marker {start} missing or duplicated")
    check(readme.count(end) == 1, f"README marker {end} missing or duplicated")
    if readme.count(start) == 1 and readme.count(end) == 1:
        sections[name] = readme.split(start, 1)[1].split(end, 1)[0]

if "top" in sections:
    rows = [line for line in sections["top"].splitlines()
            if line.startswith("| ") and line.split("|")[1].strip().isdigit()]
    check(len(rows) == TOP_COUNT,
          f"top list has {len(rows)} rows, expected {TOP_COUNT}")

if "latest" in sections:
    items = [line for line in sections["latest"].splitlines()
             if line.startswith("- [")]
    check(len(items) == LATEST_COUNT,
          f"latest list has {len(items)} items, expected {LATEST_COUNT}")

category_files = sorted((ROOT / "categories").glob("*.md"))
check(len(category_files) >= MIN_CATEGORIES,
      f"only {len(category_files)} category files, expected at least {MIN_CATEGORIES}")
if "categories" in sections:
    rows = [line for line in sections["categories"].splitlines()
            if line.startswith("| [")]
    check(len(rows) >= MIN_CATEGORIES,
          f"categories table has {len(rows)} rows, expected at least {MIN_CATEGORIES}")
    linked = re.findall(r"\(categories/([a-z0-9-]+\.md)\)", sections["categories"])
    check(len(linked) >= MIN_CATEGORIES,
          f"categories table links {len(linked)} files, expected at least {MIN_CATEGORIES}")
    for filename in linked:
        check((ROOT / "categories" / filename).is_file(),
              f"categories table links missing file categories/{filename}")

badge_lines = [line for line in readme.splitlines()
               if all(badge in line for badge in BADGES)]
check(len(badge_lines) == 1,
      "badge line with Glama, Best MCP, LobeHub and TensorBlock badges is missing")

for path in [ROOT / "README.md", *category_files]:
    text = path.read_text(encoding="utf-8")
    for slug in BANNED_SLUGS:
        check(slug not in text, f"banned slug {slug} found in {path.name}")


def git(*args):
    result = subprocess.run(["git", *args], cwd=ROOT,
                            capture_output=True, text=True)
    return result.stdout if result.returncode == 0 else ""


deleted = git("diff", "--diff-filter=D", "--name-only", "--", "README.md", "categories")
check(not deleted.strip(), f"sync would delete files: {deleted.strip()}")

total_added = total_deleted = files_changed = 0
for line in git("diff", "--numstat", "--", "README.md", "categories").splitlines():
    parts = line.split(chr(9))
    if len(parts) == 3 and parts[0].isdigit() and parts[1].isdigit():
        added, removed = int(parts[0]), int(parts[1])
        total_added += added
        total_deleted += removed
        files_changed += 1
        check(removed <= 200,
              f"{parts[2]} loses {removed} lines in one sync")
check(files_changed <= 100,
      f"sync touches {files_changed} list files, expected at most 100")
check(total_deleted <= 3000,
      f"sync deletes {total_deleted} lines, which looks like data loss")
check(total_deleted <= total_added + 1000,
      f"sync deletes {total_deleted} lines but adds only {total_added}")

if errors:
    print("Validation failed; not committing:", file=sys.stderr)
    for error in errors:
        print(f"- {error}", file=sys.stderr)
    sys.exit(1)

print(f"Validation passed: {len(category_files)} categories, "
      f"top {TOP_COUNT}, latest {LATEST_COUNT}, "
      f"diff +{total_added}/-{total_deleted} in {files_changed} files.")
