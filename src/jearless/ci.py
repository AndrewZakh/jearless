"""ci diff: the canonical fence compare of two CI config snapshots (task
tooling/99).

A CI refactor is safe when the fully merged config is canonically identical
to the target branch. Producing the snapshots is per-forge and stays in the
cookbook (GitLab: the ci/lint call with include_merged_yaml; GitHub: the
workflows are plain files — the compare here is forge-agnostic and offline:
load both YAMLs into canonical objects and report the difference.

The semantics: the root-key order is cosmetic; the JOBS' order is the
include-order contract — a reorder is a note, not a failure. Job
added/lost/changed and any non-jobs top-level change are differences.
Exit 0 = canonically identical (the note may ride along), 1 = differences
on stdout (a broken file raises the loud error instead).
"""

from pathlib import Path

from ruamel.yaml import YAML
from ruamel.yaml.error import YAMLError

from jearless.errors import JearlessError

# GitLab CI has no jobs container: the jobs sit at the root beside the
# reserved keywords. GitHub Actions wraps them in `jobs:`. The compare
# speaks both dialects (task tooling/99).
RESERVED_GITLAB = {
    "stages", "include", "variables", "workflow", "default",
    "before_script", "after_script", "image", "services", "cache", "pages",
}


def _jobs_of(data: dict) -> dict:
    """The job mapping of either dialect: the `jobs:` wrapper (GitHub) or
    the root keys minus the GitLab reserved keywords."""
    if not isinstance(data, dict):
        return {}
    if "jobs" in data:
        return data.get("jobs") or {}
    return {k: v for k, v in data.items() if k not in RESERVED_GITLAB}


def _top_of(data: dict) -> dict:
    """The non-job top level of either dialect: what the inventory's
    'everything else' covers."""
    if not isinstance(data, dict):
        return {}
    if "jobs" in data:
        return {k: v for k, v in data.items() if k != "jobs"}
    return {k: v for k, v in data.items() if k in RESERVED_GITLAB}


def _load(path: str) -> dict:
    p = Path(path)
    if not p.exists():
        raise JearlessError(f"ci diff: {path} does not exist")
    try:
        data = YAML(typ="safe").load(p)
    except YAMLError as exc:
        raise JearlessError(f"ci diff: {path} is not valid yaml: {exc}") from exc
    return data or {}


def _inventory_diff(a: dict, b: dict) -> tuple[list[str], list[str], list[str]]:
    """(added, lost, changed) job names: the canonical job inventory —
    nothing silently added, nothing silently lost, every kept job compared
    whole."""
    added = sorted(set(b) - set(a))
    lost = sorted(set(a) - set(b))
    changed = sorted(k for k in set(a) & set(b) if a[k] != b[k])
    return added, lost, changed


def _top_level_diff(a: dict, b: dict) -> list[str]:
    """Non-jobs top-level changes (stages, variables, include, workflow...):
    each key reports added / lost / changed."""
    sa, sb = set(a) - {"jobs"}, set(b) - {"jobs"}
    lines = []
    for key in sorted(sb - sa):
        lines.append(f"  + {key}: (added)")
    for key in sorted(sa - sb):
        lines.append(f"  - {key}: (lost)")
    for key in sorted(sa & sb):
        if a[key] != b[key]:
            lines.append(f"  ~ {key}: changed")
    return lines


def diff(file_a: str, file_b: str) -> int:
    data_a, data_b = _load(file_a), _load(file_b)
    jobs_a, jobs_b = _jobs_of(data_a), _jobs_of(data_b)

    print(f"ci diff: {file_a} vs {file_b}")
    added, lost, changed = _inventory_diff(jobs_a, jobs_b)
    for name in added:
        print(f"  + job {name}: added")
    for name in lost:
        print(f"  - job {name}: lost")
    for name in changed:
        va, vb = jobs_a[name], jobs_b[name]
        if isinstance(va, dict) and isinstance(vb, dict):
            touched = sorted(set(va) | set(vb))
            detail = ", ".join(k for k in touched if va.get(k) != vb.get(k))
            print(f"  ~ job {name}: changed" + (f" ({detail})" if detail else " (empty)"))
        else:
            # issue #114: anchor-carrier keys carry sequences/scalars — the
            # entry is reported changed without per-key noise, never a crash
            print(f"  ~ job {name}: changed (scalar/sequence value)")
    top = _top_level_diff(_top_of(data_a), _top_of(data_b))
    for line in top:
        print(line)

    # task tooling/99: the jobs' order is the include-order contract — a
    # reorder is a NOTE, not a failure. The root-key order is cosmetic and
    # never reported: canonical compare is order-free by construction.
    if not (added or lost or changed) and list(jobs_a) != list(jobs_b):
        print("note: job order changed — the include-order contract moved "
              f"({', '.join(list(jobs_a))} -> {', '.join(list(jobs_b))})")

    if added or lost or changed or top:
        print("canonically identical: no")
        return 1
    print("canonically identical: yes")
    return 0


def run(file_a: str, file_b: str) -> int:
    """The cli entry: the paths are the user's, relative to where they
    stand; a broken file raises the loud error, the compare exit codes are
    the contract."""
    return diff(file_a, file_b)
