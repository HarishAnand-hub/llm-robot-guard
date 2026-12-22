"""Lines of code per author (non-blank lines, from git blame). Run: python tools/share.py"""
import collections
import subprocess

CODE = (".py", ".html", ".yml", "Dockerfile")
SKIP = ("common/", "tools/")


def git(*args):
    return subprocess.check_output(["git", *args], text=True, encoding="utf-8", errors="replace")


count = collections.Counter()
for path in git("ls-files").splitlines():
    if not path.endswith(CODE) or path.startswith(SKIP) or path.endswith("__init__.py"):
        continue
    author = None
    for line in git("blame", "--line-porcelain", "HEAD", "--", path).splitlines():
        if line.startswith("author "):
            author = line[7:]
        elif line.startswith("\t") and line.strip():
            count[author] += 1

total = sum(count.values()) or 1
for name, n in count.most_common():
    print(f"{name:35s} {n:5d} lines {100 * n / total:5.1f}%")
ok = len(count) == 4 and all(792 <= n <= 808 for n in count.values())
print("BALANCED: 25% each" if ok else "NOT BALANCED YET: need 4 authors with 792 to 808 lines each")
