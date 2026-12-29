"""
Mutation check: "would my tests notice if the code broke?"

    python check.py 01                  check exercises/test_01_*.py
    python check.py 05 --solutions      run the same check on the reference solution
    python check.py all                 every exercise

Step 1: your tests must PASS against the real code.
Step 2: for each planted bug (mutant) tied to the exercise, the suite is
        re-run with that bug injected. Your tests should now FAIL.
          KILLED   → a test failed → your tests caught the bug.  Good.
          SURVIVED → everything stayed green → a gap in your tests.
        Survivors print a hint. Coverage tells you which lines ran;
        mutation checking tells you whether your asserts would notice.
"""

from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

from mutants import MUTANTS

LAB_DIR = Path(__file__).resolve().parent
EXERCISES = ("01", "02", "03", "04", "05", "05b", "06", "07", "08")


def _run_pytest(test_file: Path, mutant: str | None = None) -> subprocess.CompletedProcess[str]:
    command = [
        sys.executable, "-m", "pytest", str(test_file.relative_to(LAB_DIR)),
        "-q", "-x", "-p", "no:cacheprovider", "--no-header",
    ]
    if mutant:
        command += ["--mutant", mutant]
    return subprocess.run(
        command, cwd=LAB_DIR, capture_output=True, text=True, encoding="utf-8", errors="replace",
    )


def _find_test_file(exercise: str, folder: str) -> Path | None:
    matches = sorted((LAB_DIR / folder).glob(f"test_{exercise}_*.py"))
    return matches[0] if matches else None


def check_exercise(exercise: str, folder: str) -> tuple[int, int]:
    """Return (killed, total). total == -1 means the baseline run failed."""
    test_file = _find_test_file(exercise, folder)
    mutants = [m for m in MUTANTS.values() if exercise in m.exercises]
    print(f"\n=== Exercise {exercise}  ({folder}/{test_file.name if test_file else '?'}) ===")
    if test_file is None:
        print("  no test file found")
        return 0, -1

    baseline = _run_pytest(test_file)
    if baseline.returncode != 0:
        print("  Your tests must pass against the REAL code before mutation checking makes sense.")
        print("  (TODO tests still calling pytest.fail count as failures.)\n")
        print("\n".join("    " + line for line in baseline.stdout.strip().splitlines()[-15:]))
        return 0, -1
    print("  baseline: all tests pass on the real code")

    killed = 0
    for mutant in mutants:
        result = _run_pytest(test_file, mutant.name)
        if result.returncode == 0:
            print(f"  [SURVIVED] {mutant.name}")
            print(f"             hint: {mutant.hint}")
        else:
            killed += 1
            note = "" if result.returncode == 1 else f"  (pytest exit code {result.returncode})"
            print(f"  [KILLED]   {mutant.name}{note}")

    print(f"  score: {killed}/{len(mutants)} mutants killed")
    return killed, len(mutants)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("exercise", help="exercise number, e.g. 01, or 'all'")
    parser.add_argument("--solutions", action="store_true", help="check solutions/ instead of exercises/")
    args = parser.parse_args()

    folder = "solutions" if args.solutions else "exercises"
    exercises = EXERCISES if args.exercise == "all" else (args.exercise.zfill(2),)

    all_green = True
    for exercise in exercises:
        killed, total = check_exercise(exercise, folder)
        if total == -1 or killed < total:
            all_green = False
    return 0 if all_green else 1


if __name__ == "__main__":
    raise SystemExit(main())
