# Contributing

1. One branch per person: `<name>/<module>`. Commit only your own module, from your own GitHub account.
2. 4 to 8 small commits. `python -m pytest` passes before each.
3. Open a pull request to `main`. Merge with "Create a merge commit" (not squash).
4. Size: strictly 25% each = 800 code lines, allowed 792 to 808, tests included. Check with `python tools/share.py`. Reach it by adding or trimming real code and tests, never filler.
5. Data files (.txt, .json, .yaml data, .ttl) and docs are not counted.
6. Report measured numbers only. No API keys in git.
