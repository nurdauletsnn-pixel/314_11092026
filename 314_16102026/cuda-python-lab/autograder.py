"""Local PyTest harness: python autograder.py  (runs all module tests, prints a summary)."""
import subprocess, sys
sys.exit(subprocess.call([sys.executable, "-m", "pytest", "tests", "-v", "--tb=short"]))
