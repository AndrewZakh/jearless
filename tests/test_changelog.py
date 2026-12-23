import pytest

from jearless import changelog as changelog_mod
from jearless import gitwrap
from jearless.errors import JearlessError

REGISTRY = """\
tasks:
  p:
    - id: 1
      summary: first task
    - id: 2
      summary: second task
    - id: 3
      summary: third task
"""


@pytest.fixture
def history(origin_and_clone):
    _, clone = origin_and_clone
    (clone / "tasks.yml").write_text(REGISTRY, encoding="utf-8")
    gitwrap.run(["add", "tasks.yml"], clone)
    gitwrap.run(["commit", "-q", "-m", "registry"], clone)
    gitwrap.run(["push", "-q", "-u", "origin", "main"], clone)
    return clone


def _merge_branch(clone, branch: str, subject: str):
    gitwrap.run(["checkout", "-q", "-b", branch], clone)
    (clone / f"{branch.replace('/', '_')}.txt").write_text("done", encoding="utf-8")
    gitwrap.run(["add", "."], clone)
    gitwrap.run(["commit", "-q", "-m", f"work on {branch}"], clone)
    gitwrap.run(["push", "-q", "-u", "origin", branch], clone)
    gitwrap.run(["checkout", "-q", "main"], clone)
    gitwrap.run(["merge", "--no-ff", "-q", "-m", subject, branch], clone)
    gitwrap.run(["push", "-q", "origin", "main"], clone)


def test_both_merge_forms_and_sections(history, capsys):
    clone = history
    _merge_branch(clone, "feature/p/1-first", "Merge branch 'feature/p/1-first'")
    _merge_branch(
        clone, "feature/p/2-second", "Merge pull request #7 from owner/feature/p/2-second"
    )
    _merge_branch(clone, "fix/p/3-third", "Merge branch 'fix/p/3-third'")
    _merge_branch(clone, "docs/readme", "Merge branch 'docs/readme'")  # off-taxonomy
    assert changelog_mod.run(clone) == 0
    out = capsys.readouterr().out
    assert "### Added" in out and "- p-1: first task" in out and "- p-2: second task" in out
    assert "### Fixed" in out and "- p-3: third task" in out
    assert "docs/readme" not in out
    assert "1 off-taxonomy merge(s) skipped" in out


def test_range_by_tag_and_header(history, capsys):
    clone = history
    _merge_branch(clone, "feature/p/1-first", "Merge branch 'feature/p/1-first'")
    gitwrap.run(["tag", "v0.1.0"], clone)
    _merge_branch(clone, "feature/p/2-second", "Merge branch 'feature/p/2-second'")
    capsys.readouterr()
    changelog_mod.run(clone, from_tag="v0.1.0")
    out = capsys.readouterr().out
    assert "## Unreleased" in out and "- p-2: second task" in out
    assert "- p-1" not in out
    changelog_mod.run(clone, to_tag="v0.1.0")
    out = capsys.readouterr().out
    assert "## v0.1.0 (" in out and "- p-1: first task" in out
    assert "- p-2" not in out


def test_orphan_falls_back_to_slug(history, capsys):
    _merge_branch(history, "feature/p/99-ghost-task", "Merge branch 'feature/p/99-ghost-task'")
    changelog_mod.run(history)
    assert "- p-99: ghost task" in capsys.readouterr().out


def test_archives_extend_identity(history, capsys):
    (history / "archive_v0.9.yml").write_text(
        "tasks:\n  p:\n    - id: 77\n      summary: archived task\n", encoding="utf-8"
    )
    _merge_branch(history, "feature/p/77-old-thing", "Merge branch 'feature/p/77-old-thing'")
    changelog_mod.run(history)
    assert "- p-77: archived task" in capsys.readouterr().out


# --- double-merge resilience (task tooling/11): merge → restore → merge again ---


def _remerge_branch(clone, branch: str):
    """A second round on the same task branch: extra commit, merged again."""
    gitwrap.run(["checkout", "-q", branch], clone)
    (clone / f"{branch.replace('/', '_')}_more.txt").write_text("second round", encoding="utf-8")
    gitwrap.run(["add", "."], clone)
    gitwrap.run(["commit", "-q", "-m", "second round"], clone)
    gitwrap.run(["push", "-q", "origin", branch], clone)
    gitwrap.run(["checkout", "-q", "main"], clone)
    gitwrap.run(["merge", "--no-ff", "-q", "-m", f"Merge branch '{branch}'", branch], clone)
    gitwrap.run(["push", "-q", "origin", "main"], clone)


def test_double_merge_single_entry(history, capsys):
    clone = history
    _merge_branch(clone, "feature/p/1-first", "Merge branch 'feature/p/1-first'")
    _remerge_branch(clone, "feature/p/1-first")
    assert changelog_mod.run(clone) == 0
    out = capsys.readouterr().out
    assert out.count("- p-1: first task") == 1  # collapsed, not duplicated
    assert "1 re-merge(s) collapsed" in out  # collapsed aloud


def test_retake_fix_lands_in_fixed_not_skipped(history, capsys):
    """Task tooling/26: a DIFFERENT branch naming the same task is a declared
    re-take — new work in "Fixed", never skipped as a shipped-before artifact."""
    _merge_branch(history, "feature/p/1-first", "Merge branch 'feature/p/1-first'")
    gitwrap.run(["tag", "v0.1.0"], history)
    _merge_branch(history, "fix/p/1-first", "Merge branch 'fix/p/1-first'")
    assert changelog_mod.run(history) == 0
    out = capsys.readouterr().out
    assert "### Added" in out and "- p-1: first task" in out
    assert "### Fixed" in out and "- p-1: first task" in out.split("### Fixed")[1]
    assert "re-merge(s) collapsed" not in out  # a re-take is not an artifact


def test_first_merge_predates_range(history, capsys):
    clone = history
    _merge_branch(clone, "feature/p/1-first", "Merge branch 'feature/p/1-first'")
    gitwrap.run(["tag", "v0.1.0"], clone)
    _remerge_branch(clone, "feature/p/1-first")
    capsys.readouterr()
    changelog_mod.run(clone, from_tag="v0.1.0")
    out = capsys.readouterr().out
    assert "- p-1" not in out  # shipped in v0.1.0; the re-merge is not a new entry
    assert "1 re-merge(s) collapsed" in out


def test_single_merge_has_no_remerge_footer(history, capsys):
    _merge_branch(history, "feature/p/1-first", "Merge branch 'feature/p/1-first'")
    changelog_mod.run(history)
    out = capsys.readouterr().out
    assert "- p-1: first task" in out and "re-merge" not in out


# --- task tooling/108: the last release by ancestry, the notes form, and the
# --- release's own merges as bookkeeping ---


def test_latest_is_the_range_between_the_two_newest_tags(history, capsys):
    """`--latest` = what shipped in the last release: the two newest reachable
    tags. Neither the release before nor the unreleased work leaks in."""
    clone = history
    _merge_branch(clone, "feature/p/1-first", "Merge branch 'feature/p/1-first'")
    gitwrap.run(["tag", "v0.1.0"], clone)
    _merge_branch(clone, "feature/p/2-second", "Merge branch 'feature/p/2-second'")
    gitwrap.run(["tag", "v0.2.0"], clone)
    _merge_branch(clone, "feature/p/3-third", "Merge branch 'feature/p/3-third'")  # unreleased
    assert changelog_mod.latest_range(clone) == ("v0.1.0", "v0.2.0")
    assert changelog_mod.run(clone, latest=True) == 0
    out = capsys.readouterr().out
    assert "## v0.2.0 (" in out and "- p-2: second task" in out
    assert "- p-1" not in out and "- p-3" not in out


def test_latest_on_a_tag_checkout_is_that_tag_own_range(history, capsys):
    """The CI job and the backfill check a tag out: there `--latest` is THAT
    release — the newest tag reachable from the checked-out commit, by
    ancestry and not by the calendar."""
    clone = history
    _merge_branch(clone, "feature/p/1-first", "Merge branch 'feature/p/1-first'")
    gitwrap.run(["tag", "v0.1.0"], clone)
    _merge_branch(clone, "feature/p/2-second", "Merge branch 'feature/p/2-second'")
    gitwrap.run(["tag", "v0.2.0"], clone)
    gitwrap.run(["checkout", "-q", "v0.1.0"], clone)
    try:
        assert changelog_mod.run(clone, latest=True) == 0
    finally:
        gitwrap.run(["checkout", "-q", "main"], clone)
    out = capsys.readouterr().out
    assert "## v0.1.0 (" in out and "- p-1: first task" in out
    assert "- p-2" not in out


def test_latest_on_the_first_tag_is_the_whole_history(history, capsys):
    """No earlier tag: the range is everything up to the first release — the
    release prepare step's own precedent."""
    clone = history
    _merge_branch(clone, "feature/p/1-first", "Merge branch 'feature/p/1-first'")
    _merge_branch(clone, "feature/p/2-second", "Merge branch 'feature/p/2-second'")
    gitwrap.run(["tag", "v0.1.0"], clone)
    assert changelog_mod.latest_range(clone) == (None, "v0.1.0")
    assert changelog_mod.run(clone, latest=True) == 0
    out = capsys.readouterr().out
    assert "- p-1: first task" in out and "- p-2: second task" in out


def test_latest_without_a_tag_is_loud(history):
    """Nothing released yet — or a shallow clone without the tags: a view
    never guesses the range it renders."""
    _merge_branch(history, "feature/p/1-first", "Merge branch 'feature/p/1-first'")
    with pytest.raises(JearlessError, match="no tag is reachable"):
        changelog_mod.run(history, latest=True)


def test_latest_refuses_from_and_to(history):
    with pytest.raises(JearlessError, match="not together with --from/--to"):
        changelog_mod.run(history, from_tag="v0.1.0", latest=True)


def test_release_merge_is_bookkeeping_not_a_hole(history, capsys):
    """The release PR's own merge names release/<tag> — the branch the release
    step cuts. It sells nothing and is no hole either: on the real repository
    every release ended with a false '# N off-taxonomy merge(s) skipped'."""
    clone = history
    _merge_branch(clone, "feature/p/1-first", "Merge branch 'feature/p/1-first'")
    gitwrap.run(["tag", "v0.1.0"], clone)
    _merge_branch(clone, "release/v0.2.0", "Merge pull request #7 from owner/release/v0.2.0")
    assert changelog_mod.run(clone, from_tag="v0.1.0") == 0
    out = capsys.readouterr().out
    assert "off-taxonomy" not in out and "release/v0.2.0" not in out


@pytest.mark.parametrize(
    "sync_subject",
    [
        "Merge branch 'main' into feature/p/2-second",
        "merge origin/main into the fix: the registry union keeps both registrations",
    ],
)
def test_trunk_sync_made_inside_a_branch_is_not_a_hole(history, capsys, sync_subject):
    """A merge made INSIDE a branch to take the line's latest hangs off the
    line and takes the line as its second parent — it delivered nothing.
    Judged by the parents, so a hand-worded subject passes silently too."""
    clone = history
    _merge_branch(clone, "feature/p/1-first", "Merge branch 'feature/p/1-first'")
    gitwrap.run(["checkout", "-q", "-b", "feature/p/2-second"], clone)
    (clone / "second.txt").write_text("done", encoding="utf-8")
    gitwrap.run(["add", "."], clone)
    gitwrap.run(["commit", "-q", "-m", "work on second"], clone)
    # the line moves on while the branch is open (a sibling lands)
    gitwrap.run(["checkout", "-q", "main"], clone)
    _merge_branch(clone, "fix/p/3-third", "Merge branch 'fix/p/3-third'")
    # inside the branch: take the line's latest, then land through the PR
    gitwrap.run(["checkout", "-q", "feature/p/2-second"], clone)
    gitwrap.run(["merge", "--no-ff", "-q", "-m", sync_subject, "main"], clone)
    gitwrap.run(["checkout", "-q", "main"], clone)
    gitwrap.run(
        ["merge", "--no-ff", "-q", "-m", "Merge pull request #8 from owner/feature/p/2-second",
         "feature/p/2-second"],
        clone,
    )
    gitwrap.run(["push", "-q", "origin", "main"], clone)  # the unreleased view reads origin
    assert changelog_mod.run(clone) == 0
    out = capsys.readouterr().out
    assert "- p-1: first task" in out and "- p-2: second task" in out
    assert "- p-3: third task" in out
    assert "off-taxonomy" not in out


def test_a_task_branch_merged_into_another_is_still_a_delivery(history, capsys):
    """The boundary of the sync rule: a task branch merged into ANOTHER task
    branch (a stack) has both parents off the line — not a sync. The changelog
    still reads the task it names."""
    clone = history
    gitwrap.run(["checkout", "-q", "-b", "feature/p/2-second"], clone)
    (clone / "second.txt").write_text("done", encoding="utf-8")
    gitwrap.run(["add", "."], clone)
    gitwrap.run(["commit", "-q", "-m", "work on second"], clone)
    gitwrap.run(["checkout", "-q", "-b", "feature/p/3-third"], clone)
    (clone / "third.txt").write_text("done", encoding="utf-8")
    gitwrap.run(["add", "."], clone)
    gitwrap.run(["commit", "-q", "-m", "work on third"], clone)
    gitwrap.run(["checkout", "-q", "feature/p/2-second"], clone)
    gitwrap.run(
        ["merge", "--no-ff", "-q", "-m",
         "Merge branch 'feature/p/3-third' into feature/p/2-second", "feature/p/3-third"],
        clone,
    )
    gitwrap.run(["checkout", "-q", "main"], clone)
    gitwrap.run(
        ["merge", "--no-ff", "-q", "-m", "Merge pull request #8 from owner/feature/p/2-second",
         "feature/p/2-second"],
        clone,
    )
    gitwrap.run(["push", "-q", "origin", "main"], clone)  # the unreleased view reads origin
    assert changelog_mod.run(clone) == 0
    out = capsys.readouterr().out
    assert "- p-2: second task" in out and "- p-3: third task" in out
    assert "off-taxonomy" not in out


def test_notes_form_has_no_title_lines_and_footers_as_notes(history, capsys):
    """The release-notes form: the page and the annotation supply the title,
    so the body starts with the groups; a `#` footer would render as an H1 in
    the middle of a release page — a quoted note there. The file form keeps
    its shape (the test above pins the `# 1 off-taxonomy …` line)."""
    clone = history
    _merge_branch(clone, "feature/p/1-first", "Merge branch 'feature/p/1-first'")
    _remerge_branch(clone, "feature/p/1-first")  # a collapsed re-merge: the second footer
    _merge_branch(clone, "docs/readme", "Merge branch 'docs/readme'")  # a real hole stays honest
    assert changelog_mod.run(clone, notes=True) == 0
    out = capsys.readouterr().out
    assert out.startswith("## Added\n- p-1: first task\n")
    assert "# Changelog" not in out and "## Unreleased" not in out
    # each footer is a paragraph of its own — never glued to the entry above
    # nor to the footer before it (the v1.22.19 page carried its link glued)
    assert out.endswith(
        "\n\n> _1 off-taxonomy merge(s) skipped — the visible hole (README)_\n"
        "\n\n> _1 re-merge(s) collapsed — a task ships in the version of its first merge_\n"
    )
