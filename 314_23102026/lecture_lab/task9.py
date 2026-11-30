"""Lecture Task 9 - Git hash manifest & system log (audit.txt).
Runs:  git log --pretty=format:"%h - %cd : %s" --date=iso   inside the repo and saves audit.txt."""
import subprocess
from pathlib import Path

here = Path(__file__).resolve().parent
root = subprocess.check_output(["git", "rev-parse", "--show-toplevel"], cwd=here, text=True).strip()
log = subprocess.check_output(["git", "log", '--pretty=format:%h - %cd : %s', "--date=iso"], cwd=root, text=True)
(here / "audit.txt").write_text(log + "\n", encoding="utf-8")
print(f"audit.txt written ({len(log.splitlines())} commits) in {here}")
