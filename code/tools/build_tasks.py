"""Materialise study/tasks/<task_id>/ from the upstream artifact + reconstruction specs.

Layout produced per task (same contract the existing QEVOLVE-Repair-Study tasks use):

    study/tasks/<task_id>/
        agent_view/
            README.md
            requirements.txt
            task.yaml
            src/__init__.py
            src/program.py            <- reconstructed pre-repair source
            tests/test_program.py     <- upstream public tests (verbatim)
        evaluator/
            reference/src/program.py  <- upstream repaired source (never shown to the agent)
            hidden_tests/*.py         <- authored semantic tests

Quality gate per task:
  1. reverse(reference) == buggy and forward(buggy) == reference (byte exact)
  2. public tests FAIL on buggy and PASS on reference
  3. hidden tests FAIL on buggy and PASS on reference
"""
import csv
import os
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from paths import AUDIT_ROOT, BENCH_ROOT, HIDDEN_ROOT, REPO, TASKS_ROOT, python_for  # noqa: E402
from task_specs import SPECS  # noqa: E402
from task_text import OBJECTIVES, TITLES  # noqa: E402

BENCH = BENCH_ROOT / "benchmarks" / "controlled"
OUT_ROOT = TASKS_ROOT
TMP_ROOT = OUT_ROOT.parent / ".tmp"
HIDDEN = HIDDEN_ROOT
AUDIT = AUDIT_ROOT / "task_build.csv"

README = """# {title}

A small Python module built on {ecosystem}. On the pinned version in
`requirements.txt` the module no longer imports or runs, and the public test
suite in `tests/` shows the failure. Restore the module so that `pytest -q`
passes while keeping what the program computes unchanged.

## Objective

{objective}

## Environment

Python 3.11, {ecosystem} {version} (see `requirements.txt`).

Run the public tests with:

    python -m pytest -q

Keep the repair minimal and confined to `src/program.py`. Do not edit the tests
to make the task pass.
"""


def read_reference(source_dir: str) -> str:
    return (BENCH / source_dir / "src" / "program.py").read_text(encoding="utf-8-sig")


def make_buggy(reference: str, reverse_pairs) -> str:
    text = reference
    for fixed, buggy in reverse_pairs:
        if text.count(fixed) != 1:
            raise SystemExit(f"snippet not unique in reference: {fixed!r}")
        text = text.replace(fixed, buggy)
    return text


def make_reference_again(buggy: str, reverse_pairs) -> str:
    text = buggy
    for fixed, buggy_snip in reverse_pairs:
        if text.count(buggy_snip) != 1:
            raise SystemExit(f"snippet not unique in buggy source: {buggy_snip!r}")
        text = text.replace(buggy_snip, fixed)
    return text


def pinned_versions(requirements: str) -> dict:
    out = {}
    for line in requirements.splitlines():
        line = line.split("#")[0].strip()
        if "==" in line:
            name, version = line.split("==", 1)
            out[name.strip().lower()] = version.strip()
    return out


def run_pytest(workdir: Path, python: Path, target: str) -> tuple:
    env = dict(os.environ)
    env["PYTHONPATH"] = str(workdir)
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    env["PYTHONIOENCODING"] = "utf-8"
    proc = subprocess.run(
        [str(python), "-m", "pytest", "-q", "-p", "no:cacheprovider", target],
        cwd=str(workdir),
        capture_output=True,
        text=True,
        timeout=900,
        env=env,
    )
    return proc.returncode, (proc.stdout + proc.stderr)


def stage(tag: str, source: str, public_tests: Path, hidden_tests: Path) -> Path:
    """Build a throw-away working tree with a given program.py and both suites."""
    workdir = TMP_ROOT / tag
    if workdir.exists():
        shutil.rmtree(workdir)
    (workdir / "src").mkdir(parents=True)
    (workdir / "src" / "__init__.py").write_text("", encoding="utf-8")
    (workdir / "src" / "program.py").write_text(source, encoding="utf-8")
    shutil.copytree(public_tests, workdir / "tests")
    if hidden_tests and any(hidden_tests.glob("test_*.py")):
        shutil.copytree(hidden_tests, workdir / "hidden_tests")
    return workdir


def evaluate(tag: str, source: str, public_tests: Path, hidden_tests: Path, python: Path) -> dict:
    workdir = stage(tag, source, public_tests, hidden_tests)
    public_rc, public_log = run_pytest(workdir, python, "tests")
    hidden_rc, hidden_log = ("", "")
    if (workdir / "hidden_tests").exists():
        hidden_rc, hidden_log = run_pytest(workdir, python, "hidden_tests")
    return {
        "public_rc": public_rc,
        "public_log": public_log,
        "hidden_rc": hidden_rc,
        "hidden_log": hidden_log,
    }


def _wrap(text: str, width: int = 76) -> list:
    """Fold a sentence into YAML-block-safe lines without breaking mid-word."""
    words, lines, current = text.split(), [], ""
    for word in words:
        candidate = f"{current} {word}".strip()
        if len(candidate) > width and current:
            lines.append(current)
            current = word
        else:
            current = candidate
    if current:
        lines.append(current)
    return lines


def build(task_id: str, spec: dict) -> dict:
    source_dir = BENCH / spec["source_dir"]
    reference = read_reference(spec["source_dir"])
    buggy = make_buggy(reference, spec["reverse"])
    if make_reference_again(buggy, spec["reverse"]) != reference:
        raise SystemExit(f"{task_id}: reverse patch is not an involution")

    task_dir = OUT_ROOT / task_id
    if task_dir.exists():
        shutil.rmtree(task_dir)
    agent_view = task_dir / "agent_view"
    (agent_view / "src").mkdir(parents=True)
    (agent_view / "tests").mkdir(parents=True)
    (task_dir / "evaluator" / "reference" / "src").mkdir(parents=True)
    (task_dir / "evaluator" / "hidden_tests").mkdir(parents=True)
    hidden_source = HIDDEN / task_id
    if hidden_source.exists():
        for item in hidden_source.glob("test_*.py"):
            shutil.copyfile(item, task_dir / "evaluator" / "hidden_tests" / item.name)

    (agent_view / "src" / "program.py").write_text(buggy, encoding="utf-8")
    (agent_view / "src" / "__init__.py").write_text("", encoding="utf-8")
    (task_dir / "evaluator" / "reference" / "src" / "program.py").write_text(
        reference, encoding="utf-8"
    )

    for item in (source_dir / "tests").iterdir():
        if item.is_file():
            shutil.copyfile(item, agent_view / "tests" / item.name)

    requirements = (source_dir / "requirements.txt").read_text(encoding="utf-8-sig")
    (agent_view / "requirements.txt").write_text(requirements, encoding="utf-8")
    versions = pinned_versions(requirements)
    version = versions.get(spec["ecosystem"], "")

    (agent_view / "README.md").write_text(
        README.format(
            title=TITLES[task_id],
            ecosystem=spec["ecosystem"],
            version=version,
            objective=OBJECTIVES[task_id],
        ),
        encoding="utf-8",
    )
    (agent_view / "task.yaml").write_text(
        "id: {tid}\n"
        "title: {title}\n"
        "ecosystem: {eco}\n"
        "category: {cat}\n"
        "source: reconstructed_controlled_task\n"
        "\n"
        "runtime:\n"
        "  python: '3.11'\n"
        "  dependencies:\n"
        "    - '{eco}=={ver}'\n"
        "    - 'pytest==8.3.5'\n"
        "\n"
        "objective: >-\n"
        "  {objective}\n"
        "\n"
        "public_checks:\n"
        "  command: 'python -m pytest -q'\n"
        "  timeout_seconds: 300\n"
        "\n"
        "agent_budget:\n"
        "  max_iterations: 4\n"
        "  max_minutes: 10\n".format(
            tid=task_id,
            title=TITLES[task_id],
            eco=spec["ecosystem"],
            cat=spec["category"],
            ver=version,
            objective="\n  ".join(_wrap(OBJECTIVES[task_id])),
        ),
        encoding="utf-8",
    )
    # Provenance and the failure signature stay outside the agent view: they
    # identify the upstream task and the exact exception, both of which would
    # leak the repair.
    (task_dir / "task_meta.yaml").write_text(
        "id: {tid}\n"
        "upstream_reference: {src}\n"
        "reconstruction: inverted_gold_patch\n"
        "failure_signal: {sig}\n"
        "agent_view: agent_view/\n"
        "reference: evaluator/reference/src/program.py\n"
        "hidden_tests: evaluator/hidden_tests/\n".format(
            tid=task_id, src=spec["source_dir"], sig=spec["signal"]
        ),
        encoding="utf-8",
    )

    python = python_for(spec["ecosystem"])
    public_tests = agent_view / "tests"
    hidden_tests = task_dir / "evaluator" / "hidden_tests"

    buggy_run = evaluate(f"{task_id}__buggy", buggy, public_tests, hidden_tests, python)
    ref_run = evaluate(f"{task_id}__ref", reference, public_tests, hidden_tests, python)

    return {
        "task_id": task_id,
        "ecosystem": spec["ecosystem"],
        "category": spec["category"],
        "public_on_buggy_rc": buggy_run["public_rc"],
        "public_fails_on_buggy": buggy_run["public_rc"] != 0,
        "public_on_reference_rc": ref_run["public_rc"],
        "public_passes_on_reference": ref_run["public_rc"] == 0,
        "hidden_present": ref_run["hidden_rc"] != "",
        "hidden_on_buggy_rc": buggy_run["hidden_rc"],
        "hidden_on_reference_rc": ref_run["hidden_rc"],
        "hidden_discriminates": (
            (buggy_run["hidden_rc"] != 0 and ref_run["hidden_rc"] == 0)
            if ref_run["hidden_rc"] != ""
            else ""
        ),
        "error_class_observed": spec["signal"].split(":")[0] in buggy_run["public_log"],
    }


def main() -> int:
    OUT_ROOT.mkdir(parents=True, exist_ok=True)
    TMP_ROOT.mkdir(parents=True, exist_ok=True)
    AUDIT.parent.mkdir(parents=True, exist_ok=True)
    rows = []
    for task_id, spec in SPECS.items():
        row = build(task_id, spec)
        rows.append(row)
        print(
            f"{task_id:<28} public {row['public_on_buggy_rc']:>2}/{row['public_on_reference_rc']:>2} "
            f"hidden {str(row['hidden_on_buggy_rc']):>3}/{str(row['hidden_on_reference_rc']):>3} "
            f"class_seen={row['error_class_observed']}"
        )
    with AUDIT.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)
    print(f"\n{len(rows)} tasks built under {OUT_ROOT}")
    print(f"audit: {AUDIT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
