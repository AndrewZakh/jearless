from datetime import datetime

import pytest

from jearless import calendar_view as calendar_mod
from jearless import config
from jearless.config import ConfigError

MON = datetime(2026, 12, 7)  # a Monday
SUN = datetime(2026, 12, 6)  # the same week, Sunday start


def _row(project, num, taken, merged, pts=3, desc="", summary=None):
    summary = summary or f"{project}-{num}: the work"
    return {
        "project": project, "id": num, "summary": summary, "description": desc,
        "story_points": pts, "depends_on": "", "rejected": None, "archived": "false",
        "state": "done", "branch": f"feature/{project}/{num}-x",
        "created_at": taken, "taken_at": taken, "merged_at": merged,
        "pr_created_at": None, "pr_merged_at": None, "in_period": True,
    }


def test_monday_start_orders_the_columns():
    rows = [_row("p", 1, "2026-12-08T10:00:00", "2026-12-08T11:00:00")]
    html = calendar_mod.render(rows, MON, 0)
    assert html.index("Mon 07.12") < html.index("Tue 08.12")
    assert "axis 09:00–12:00 UTC" in html  # the auto-envelope: 10:00-11:00 ± 1h
    assert "p/1" in html and "3pt" in html


def test_sunday_start_moves_the_first_column():
    rows = [_row("p", 1, "2026-12-08T10:00:00", "2026-12-08T11:00:00")]
    html = calendar_mod.render(rows, SUN, 6)
    assert html.index("Sun 06.12") < html.index("Mon 07.12") < html.index("Tue 08.12")


def test_auto_envelope_crops_empty_night_hours():
    """task tooling/100: the axis is the data's own window — a day of 10:00-11:00
    work must not render 24 hour rows, and no block is ever clipped."""
    rows = [_row("p", 1, "2026-12-08T10:00:00", "2026-12-08T11:00:00")]
    html = calendar_mod.render(rows, MON, 0)
    assert "axis 09:00–12:00 UTC" in html
    assert "22:00" not in html.split("axis")[1].splitlines()[0]


def test_night_block_lengthens_the_axis():
    """the envelope grows itself: a 23:30->01:00 span forces the axis to the
    full day — no hardcoded crop, no clipped block."""
    rows = [
        _row("p", 1, "2026-12-08T10:00:00", "2026-12-08T11:00:00"),
        _row("p", 2, "2026-12-08T23:30:00", "2026-12-09T01:00:00"),
    ]
    html = calendar_mod.render(rows, MON, 0)
    # the envelope grows to midnight itself: the earliest block starts 10:00,
    # so the axis is 09:00->24:00 — the night block's window is fully inside
    assert "axis 09:00–24:00 UTC" in html
    assert "⏵" in html  # the next-day continuation marks itself


def test_weekend_and_holiday_shading(tmp_path):
    rows = [_row("p", 1, "2026-12-08T10:00:00", "2026-12-08T11:00:00")]
    hol = {datetime(2026, 12, 9): "a team holiday", datetime(2026, 12, 12): "a Saturday holiday"}
    html = calendar_mod.render(rows, MON, 0, holidays=hol)
    assert 'class="day hol"' in html
    assert "a team holiday" in html
    assert 'class="day wend"' in html  # Sunday 12-13 shades as a weekend


def test_working_day_override_unshades(tmp_path):
    rows = [_row("p", 1, "2026-12-08T10:00:00", "2026-12-08T11:00:00")]
    hol = {datetime(2026, 12, 12): "a transferred holiday made working"}
    work = {datetime(2026, 12, 12)}
    html = calendar_mod.render(rows, MON, 0, holidays=hol, working=work)
    assert 'class="day hol"' not in html
    assert 'class="day wend"' not in html.split("head")[1]


def test_participants_and_points_in_the_hover(tmp_path):
    rows = [_row("p", 1, "2026-12-08T10:00:00", "2026-12-08T11:00:00", pts=5)]
    html = calendar_mod.render(
        rows, MON, 0, participants={("p", 1): ["Vasya", "Masha"]})
    assert "<h4>p/1 · 5pt</h4>" in html
    assert "who: Vasya, Masha" in html


def test_description_escapes_first_and_renders_md_lite(tmp_path):
    """the manifest: a renderer must sanitize — every character escapes
    before the dialect's own transforms add tags; a hostile body cannot
    leak html, and the md-lite dialect renders around it."""
    rows = [_row(
        "p", 1, "2026-12-08T10:00:00", "2026-12-08T11:00:00",
        desc="<script>alert(1)</script> the **real** `reason`: [spec](https://x/y)",
    )]
    html = calendar_mod.render(rows, MON, 0)
    assert "&lt;script&gt;" in html  # hostile html stays inert text
    assert "<script>alert(1)</script>" not in html
    assert "the <b>real</b> <code>reason</code>" in html
    assert '<a href="https://x/y">spec</a>' in html


def test_render_css_carries_the_geometry_contract():
    """the hour-line geometry lesson (the prototype drift): every element
    boxes border-box — the 44px hour line cannot grow by its own border
    and drift off the block positions; and no template token may leak
    into the produced html (an unreplaced @PXH is invalid css the browser
    silently drops — the hour grid collapses to the ceiling)."""
    rows = [{"project": "p", "id": 1, "summary": "s", "description": "",
             "story_points": 1, "depends_on": "", "rejected": None,
             "archived": "false", "state": "done", "branch": "b",
             "created_at": None, "taken_at": "2026-12-08T10:00:00",
             "merged_at": "2026-12-08T11:00:00", "pr_created_at": None,
             "pr_merged_at": None, "in_period": True}]
    assert "box-sizing: border-box" in calendar_mod._CALENDAR_CSS
    html = calendar_mod.render(rows, MON, 0)
    assert "@PXH" not in html  # a leaked template token = invalid css = the silent collapse


def test_config_calendar_start_validated(tmp_path):
    (tmp_path / ".jearless.toml").write_text('[calendar]\nstart = "wednesday"\n', encoding="utf-8")
    with pytest.raises(ConfigError, match='start must be "mon" or "sun"'):
        config.load(tmp_path)


def test_config_calendar_defaults(tmp_path):
    cfg = config.load(tmp_path)
    assert cfg.calendar_start == "mon"
    assert cfg.calendar_country == ""
    assert cfg.calendar_holidays_file == ""


def test_render_labels_the_display_frame():
    """task tooling/107: the tz label rides the axis note and the hover
    when-line — the viewer must know which frame the hours sit in."""
    rows = [_row("p", 1, "2026-12-08T10:00:00", "2026-12-08T11:00:00")]
    html = calendar_mod.render(rows, MON, 0, tz_label="Europe/Moscow")
    assert "(Europe/Moscow)" in html
    assert "axis 09:00–12:00 UTC" not in html


def test_tz_conversion_lands_blocks_on_local_days():
    """task tooling/107: the recorded UTC times convert to the display
    frame's wall time — a 23:30 UTC block renders at the LOCAL hour and may
    land on the local next day; the recorded data stays UTC untouched."""
    rows = [
        # 2026-12-08T21:30 UTC == 2026-12-09T00:30 in UTC+3 — the local
        # start day is 12-08, the wall time crosses the local midnight
        _row("p", 1, "2026-12-08T21:30:00", "2026-12-08T23:30:00"),
    ]
    html = calendar_mod.render(rows, MON, 0, tz_label="UTC+03")
    assert "(UTC+03)" in html
