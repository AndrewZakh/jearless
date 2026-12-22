from pathlib import Path

import pytest

from jearless import config
from jearless.config import ConfigError


def test_defaults_without_file(tmp_path: Path):
    cfg = config.load(tmp_path)
    m = cfg.match_branch("feature/door_design/16-paint-it-black")
    assert m is not None
    assert m.group("project") == "door_design"
    assert m.group("num") == "16"
    assert m.group("slug") == "paint-it-black"
    # no slug is also valid; hyphens instead of slashes are not our format
    assert cfg.match_branch("feature/door_design/16") is not None
    assert cfg.match_branch("feature-door_design-16") is None
    assert cfg.sections["feature"] == "Added"


def test_custom_config_overrides(tmp_path: Path):
    # literal string (single quotes): TOML does not require escaping \d.
    # task tooling/90: the raw pattern overrides the MATCH side, and the
    # work_pattern template must render names the pattern accepts — the
    # load refuses the old footgun where take bred invisible branches.
    toml_text = (
        "[branch]\n"
        r"pattern = '^(?P<type>feat)/(?P<project>[a-z]+)/(?P<num>\d+)$'" + "\n"
        r"work_pattern = 'feat/{project}/{num}'" + "\n"
        "\n"
        "[changelog.sections]\n"
        'feat = "New features"\n'
    )
    (tmp_path / ".jearless.toml").write_text(toml_text, encoding="utf-8")
    cfg = config.load(tmp_path)
    assert cfg.match_branch("feat/door/1") is not None
    assert cfg.match_branch("feature/door/1") is None
    assert cfg.work_pattern == "feat/{project}/{num}"
    assert cfg.sections["feat"] == "New features"
    assert cfg.sections["feature"] == "Added"  # defaults are not wiped


def test_work_pattern_without_compatible_override_rejected(tmp_path: Path):
    """task tooling/90: the take side would render 'feature/p/1-s' — a name
    the configured match pattern never accepts. The load refuses loudly:
    invisible branches are the tooling/90 sin this exists to prevent."""
    toml_text = "[branch]\n" + r"pattern = '^(?P<type>feat)/(?P<project>[a-z]+)/(?P<num>\d+)$'" + "\n"
    (tmp_path / ".jearless.toml").write_text(toml_text, encoding="utf-8")
    with pytest.raises(ConfigError, match="invisible to the join"):
        config.load(tmp_path)


def test_broken_pattern_rejected(tmp_path: Path):
    (tmp_path / ".jearless.toml").write_text('[branch]\npattern = "([a-z"\n', encoding="utf-8")
    with pytest.raises(ConfigError):
        config.load(tmp_path)


def test_pattern_without_required_groups_rejected(tmp_path: Path):
    (tmp_path / ".jearless.toml").write_text('[branch]\npattern = "^.*$"\n', encoding="utf-8")
    with pytest.raises(ConfigError):
        config.load(tmp_path)


def test_duplicate_threshold_default_and_override(tmp_path: Path):
    assert config.load(tmp_path).duplicate_threshold == 0.6
    (tmp_path / ".jearless.toml").write_text(
        "[duplicate]\nthreshold = 0.9\n", encoding="utf-8"
    )
    assert config.load(tmp_path).duplicate_threshold == 0.9


def test_duplicate_threshold_validated(tmp_path: Path):
    (tmp_path / ".jearless.toml").write_text(
        "[duplicate]\nthreshold = 1.5\n", encoding="utf-8"
    )
    with pytest.raises(ConfigError):
        config.load(tmp_path)


def test_rag_aging_days_default_and_override(tmp_path: Path):
    assert config.load(tmp_path).rag_aging_days == 3
    (tmp_path / ".jearless.toml").write_text("[rag]\naging_days = 14\n", encoding="utf-8")
    assert config.load(tmp_path).rag_aging_days == 14


def test_rag_aging_days_validated(tmp_path: Path):
    (tmp_path / ".jearless.toml").write_text("[rag]\naging_days = 0\n", encoding="utf-8")
    with pytest.raises(ConfigError):
        config.load(tmp_path)
    (tmp_path / ".jearless.toml").write_text('[rag]\naging_days = "3"\n', encoding="utf-8")
    with pytest.raises(ConfigError):
        config.load(tmp_path)


def test_merge_extra_subject_patterns(tmp_path: Path):
    """task tooling/104: custom merge-message templates (a Forgejo instance
    with its own MERGE_TEMPLATE) — the regexes compile, must capture the
    branch as the first group, and ride into match resolution."""
    (tmp_path / ".jearless.toml").write_text(
        '[merge]\n'
        "extra_subject_patterns = [\"^Merged PR: (\\\\S+) by \\\\S+$\"]\n",
        encoding="utf-8",
    )
    cfg = config.load(tmp_path)
    m = cfg.match_branch("whatever")
    assert cfg.merge_extra_patterns[0].match("Merged PR: feature/p/1-x by vasya").group(1) == "feature/p/1-x"


def test_merge_extra_pattern_without_group_rejected(tmp_path: Path):
    (tmp_path / ".jearless.toml").write_text(
        '[merge]\nextra_subject_patterns = ["^no captures here$"]\n', encoding="utf-8"
    )
    with pytest.raises(ConfigError, match="must capture the branch"):
        config.load(tmp_path)


def test_merge_extra_pattern_broken_regex_rejected(tmp_path: Path):
    (tmp_path / ".jearless.toml").write_text(
        '[merge]\nextra_subject_patterns = ["([unclosed"]\n', encoding="utf-8"
    )
    with pytest.raises(ConfigError, match="does not compile"):
        config.load(tmp_path)
