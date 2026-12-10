import pytest

from jearless import add as add_mod
from jearless import describe as describe_mod
from jearless import errors, gitwrap, registry

REGISTRY = """\
tasks:
  p:
    - id: 1
      summary: first task
"""


@pytest.fixture
def repo(origin_and_clone):
    _, clone = origin_and_clone
    (clone / ".jearless").mkdir()
    (clone / ".jearless" / "tasks.yml").write_text(REGISTRY, encoding="utf-8")
    gitwrap.run(["add", ".jearless/tasks.yml"], clone)
    gitwrap.run(["commit", "-q", "-m", "registry"], clone)
    gitwrap.run(["push", "-q", "-u", "origin", "main"], clone)
    return clone


def test_add_writes_the_description_at_birth(tmp_path):
    add_mod.add(tmp_path, "p", "a task", description="what and why: the **md** body")
    # a non-repo add births the registry in the canonical .jearless home
    task = registry.load_path(tmp_path / ".jearless" / "tasks.yml").tasks["p"][0]
    assert task.description == "what and why: the **md** body"


def test_add_without_description_stays_empty(tmp_path):
    add_mod.add(tmp_path, "p", "a task")
    assert registry.load_path(tmp_path / ".jearless" / "tasks.yml").tasks["p"][0].description == ""


def test_describe_replaces_from_file_and_round_trips(repo):
    """task tooling/89: the md-lite body — paragraphs, a list, inline code,
    a link — written to the registry, parsed back exactly, and clean for
    the whitespace hooks (the tooling/86 trim must not eat the body)."""
    md = (
        "## why\n\n- the parser is the `join`\n- the export carries it whole\n\n"
        "see [the spec](spec.md) before touching the loader."
    )
    (repo / "desc.md").write_text(md, encoding="utf-8")
    assert describe_mod.describe(repo, "p", 1, file=str(repo / "desc.md")) == 0
    task = registry.load_path(repo / ".jearless" / "tasks.yml").tasks["p"][0]
    assert task.description == md
    text = (repo / ".jearless" / "tasks.yml").read_text(encoding="utf-8")
    dirty = [l for l in text.splitlines() if l != l.rstrip()]
    assert dirty == [], f"the body shipped with trailing spaces: {dirty}"
    # md reads as md: the literal block, not a quoted one-liner of \n escapes
    assert "description: |-" in text
    assert "\\n" not in text


def test_describe_normalizes_trailing_whitespace(repo):
    """md-lite has no hard breaks: the author's trailing spaces (and the
    outer whitespace) normalize away at write time — what the house trim
    would otherwise strip is gone by the author's own pen. Leading
    indentation stays verbatim: nested lists are legitimate md-lite."""
    (repo / "desc.md").write_text("  \nbody line   \n\n  tail  \n\n", encoding="utf-8")
    describe_mod.describe(repo, "p", 1, file=str(repo / "desc.md"))
    task = registry.load_path(repo / ".jearless" / "tasks.yml").tasks["p"][0]
    assert task.description == "body line\n\n  tail"


def test_describe_from_stdin(repo, monkeypatch):
    monkeypatch.setattr("sys.stdin", type("S", (), {"read": lambda self: "stdin body"})())
    describe_mod.describe(repo, "p", 1, file="-")
    task = registry.load_path(repo / ".jearless" / "tasks.yml").tasks["p"][0]
    assert task.description == "stdin body"


def test_describe_empty_file_clears(repo, capsys):
    (repo / "empty.md").write_text("\n", encoding="utf-8")
    describe_mod.describe(repo, "p", 1, file=str(repo / "empty.md"))
    assert "the description cleared" in capsys.readouterr().out
    task = registry.load_path(repo / ".jearless" / "tasks.yml").tasks["p"][0]
    assert task.description == ""


def test_describe_unknown_task_refuses_loudly(repo):
    with pytest.raises(errors.JearlessError, match="no such task"):
        describe_mod.describe(repo, "p", 99, file="-")
    assert gitwrap.out(["status", "--porcelain"], repo) == ""


def test_describe_without_a_home_refuses(repo):
    with pytest.raises(errors.JearlessError, match="--file"):
        describe_mod.describe(repo, "p", 1, file=None)
