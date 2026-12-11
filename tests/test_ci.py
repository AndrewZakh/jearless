import pytest

from jearless import ci
from jearless.errors import JearlessError

GITLAB_A = """\
stages: [build, deploy]
include: [common.yml]
build:
  script: make
deploy:
  script: ./ship.sh
"""

GITLAB_B_IDENTICAL = GITLAB_A


def _write(tmp_path, name, text):
    p = tmp_path / name
    p.write_text(text, encoding="utf-8")
    return str(p)


def test_identical_snapshots_exit_zero(tmp_path, capsys):
    a = _write(tmp_path, "a.yml", GITLAB_A)
    b = _write(tmp_path, "b.yml", GITLAB_B_IDENTICAL)
    assert ci.run(a, b) == 0
    out = capsys.readouterr().out
    assert "canonically identical: yes" in out


def test_root_key_order_is_cosmetic(tmp_path, capsys):
    """task tooling/99: the canonical compare is order-free at the top
    level — a re-serialization that moves root keys changes nothing."""
    a = _write(tmp_path, "a.yml", GITLAB_A)
    b = _write(tmp_path, "b.yml", "deploy:\n  script: ./ship.sh\nbuild:\n  script: make\nstages: [build, deploy]\ninclude: [common.yml]\n")
    assert ci.run(a, b) == 0
    assert "canonically identical: yes" in capsys.readouterr().out


def test_job_reorder_is_a_note_not_a_failure(tmp_path, capsys):
    """task tooling/99: the jobs' order is the include-order contract — a
    reorder is reported as a note and still exits 0."""
    a = _write(tmp_path, "a.yml", GITLAB_A)
    b = _write(tmp_path, "b.yml", "stages: [build, deploy]\ninclude: [common.yml]\ndeploy:\n  script: ./ship.sh\nbuild:\n  script: make\n")
    assert ci.run(a, b) == 0
    out = capsys.readouterr().out
    assert "note: job order changed" in out
    assert "canonically identical: yes" in out


def test_job_added_lost_changed_exit_one(tmp_path, capsys):
    a = _write(tmp_path, "a.yml", GITLAB_A)
    b = _write(
        tmp_path,
        "b.yml",
        "stages: [build, deploy]\nbuild:\n  script: make\n"
        "deploy:\n  script: ./ship-v2.sh\nsmoke:\n  script: ./smoke.sh\n",
    )
    assert ci.run(a, b) == 1
    out = capsys.readouterr().out
    assert "+ job smoke: added" in out
    assert "canonically identical: no" in out
    # deploy kept its name but changed its script — the detail names it
    assert "~ job deploy: changed (script)" in out


def test_top_level_change_reported(tmp_path, capsys):
    a = _write(tmp_path, "a.yml", GITLAB_A)
    b = _write(tmp_path, "b.yml", GITLAB_A.replace("include: [common.yml]", "include: [common.yml, extra.yml]"))
    assert ci.run(a, b) == 1
    out = capsys.readouterr().out
    assert "~ include: changed" in out


def test_github_shape_passes_the_same_logic(tmp_path, capsys):
    """The compare is forge-agnostic: both dialects carry a top-level jobs
    mapping, and the fence semantics do not care about the dialect."""
    a = _write(tmp_path, "a.yml", "jobs:\n  build:\n    steps: [checkout, test]\n")
    b = _write(tmp_path, "b.yml", "jobs:\n  build:\n    steps: [checkout, test, lint]\n")
    assert ci.run(a, b) == 1
    out = capsys.readouterr().out
    assert "~ job build: changed (steps)" in out


def test_missing_file_raises_loud(tmp_path):
    with pytest.raises(JearlessError, match="does not exist"):
        ci.run(str(tmp_path / "nope.yml"), str(tmp_path / "also-nope.yml"))


def test_broken_yaml_raises_loud(tmp_path):
    a = _write(tmp_path, "a.yml", GITLAB_A)
    b = _write(tmp_path, "b.yml", "jobs: [unclosed\n")
    with pytest.raises(JearlessError, match="not valid yaml"):
        ci.run(a, b)


def test_list_valued_anchor_keys_do_not_crash(tmp_path, capsys):
    """issue #114: hidden anchor-carrier keys (.gating-product-paths:) carry
    SEQUENCE values — the inventory defensibly treats them as jobs, but the
    changed-detail path called .get on a list and crashed. The detail now
    guards non-mapping values: changed, no per-key noise."""
    a = _write(tmp_path, "a.yml", "stages: [b]\n.gating-product-paths:\n  - data/**/*\n")
    b = _write(tmp_path, "b.yml", "stages: [b]\n.gating-product-paths:\n  - data/**/*\n  - _modules/**/*\n")
    assert ci.run(a, b) == 1
    out = capsys.readouterr().out
    assert "~ job .gating-product-paths: changed (scalar/sequence value)" in out
