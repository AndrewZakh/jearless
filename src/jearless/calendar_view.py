"""calendar: the week calendar view — 7 columns, tasks as taken-to-merged
blocks on the hour grid (task tooling/100).

The honesty frame (the manifest: hours are not measured): the blocks are
EVENT MARKS as recorded by git/forge — taken_at to merged_at, UTC — never
"the hours a human worked"; idle inside a span draws as part of the span.
Times render as recorded (UTC), the footer says so.

The axis is an auto-envelope: the data draws its own window (min start −
1h, max end + 1h). No hardcoded crop — a night merge lengthens the axis
itself, and no block is ever clipped. An empty week unfolds to full days.

Weekends (Sat/Sun) are shaded always. Holidays come in three tiers, most
specific wins: (1) [calendar] holidays_file — the team's own calendar, a
list of holidays plus working_days overrides (a transferred working day
un-shades); (2) [calendar] country — the state calendar via the OPTIONAL
`holidays` extra (a missing extra degrades loudly to weekends, never a
crash); (3) weekends. The markdown descriptions render escape-first: every
character is escaped before the md-lite transforms add the tool's own tags
— a hostile body cannot leak html (the manifest: a renderer must sanitize).

The cli: `jear calendar [--date DATE] [--start mon|sun] [--output FILE]`.
The week containing DATE renders; the default start comes from the config.
"""

import html as html_lib
import re
import sys
from collections import Counter
from datetime import datetime, timedelta
from pathlib import Path

from ruamel.yaml import YAML
from ruamel.yaml.error import YAMLError

from jearless import config, gitwrap
from jearless.errors import JearlessError

PXH = 44
PAD_MIN = 60
DAY_NAMES = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]

# The standalone-self-containment contract (task tooling/106): the output
# opens in a bare browser too — every var() carries an inline fallback
# (github-light palette), so no host theme is required. An embedded host
# panel overrides via its own vars: the nearest definition wins.
_CALENDAR_FALLBACKS = {
    "--card": "#ffffff",
    "--foreground": "#1f2328",
    "--muted": "#f6f8fa",
    "--muted-foreground": "#57606a",
    "--border": "#d0d7de",
    "--blue": "#0969da",
    "--green": "#1a7f37",
    "--yellow": "#9a6700",
}
_PALETTE = [
    f"var({name}, {fallback})"
    for name, fallback in _CALENDAR_FALLBACKS.items()
    if name in ("--blue", "--green", "--yellow", "--muted-foreground")
]
_CALENDAR_CSS = """
#jcal, #jcal * { box-sizing: border-box; }
#jcal { font: 13px/1.35 system-ui, sans-serif; color: var(--foreground); }
#jcal h2 { margin: 4px 0 10px; }
#jcal h3 { margin: 18px 0 6px; }
#jcal .utc { font-size: 11px; color: var(--muted-foreground); font-weight: normal; }
#jcal .cal { display: grid; grid-template-columns: 52px repeat(7, 1fr); gap: 2px; }
#jcal .head { text-align: center; font-weight: 600; padding: 4px 2px;
  border-bottom: 2px solid var(--border); }
#jcal .head.wend { background: var(--muted); }
#jcal .head .hol { display: block; font-size: 9px; font-weight: normal;
  color: var(--muted-foreground); }
#jcal .gut, #jcal .day { position: relative; }
#jcal .day { border-left: 1px solid var(--border); background: var(--card); }
#jcal .day.wend { background: var(--muted); }
#jcal .day.hol { background: var(--muted);
  background-image: repeating-linear-gradient(45deg, transparent 0 6px, var(--border) 6px 7px); }
#jcal .hl { height: @PXHpx; border-bottom: 1px dashed var(--border); }
#jcal .gut-h { height: @PXHpx; font-size: 10px; color: var(--muted-foreground);
  text-align: right; padding-right: 6px; transform: translateY(-7px); }
#jcal .blk { position: absolute; left: 3px; right: 3px; border: 1.5px solid;
  border-left-width: 5px; border-radius: 5px; padding: 2px 4px; overflow: visible;
  background: var(--card) !important; cursor: help; }
#jcal .blk b { display: block; font-size: 11px; white-space: nowrap; overflow: hidden;
  text-overflow: ellipsis; padding-right: 26px; }
#jcal .blk .chip { position: absolute; top: 1px; right: 2px; font-size: 9px;
  color: var(--muted-foreground); background: var(--card);
  border: 1px solid var(--border); border-radius: 6px; padding: 0 4px; }
#jcal .blk i { display: block; font-size: 10px; font-style: normal;
  color: var(--muted-foreground); white-space: nowrap; overflow: hidden;
  text-overflow: ellipsis; }
#jcal .blk .tip { display: none; position: absolute; top: 100%; left: 0;
  min-width: 260px; max-width: 340px; z-index: 20; background: var(--card);
  border: 1px solid var(--border); border-radius: 6px; padding: 8px 10px;
  box-shadow: 0 6px 18px var(--border); cursor: default; }
#jcal .blk:hover .tip { display: block; }
#jcal .blk:hover { z-index: 30; }
#jcal .tip h4 { margin: 0 0 6px; font-size: 12px; }
#jcal .tip .sum { margin: 0 0 6px; font-size: 11px; color: var(--foreground); }
#jcal .tip .when { font-size: 11px; color: var(--muted-foreground); margin: 0 0 2px; }
#jcal .tip .who { font-size: 11px; color: var(--muted-foreground);
  border-bottom: 1px dashed var(--border); padding-bottom: 4px; }
#jcal .tip p { margin: 4px 0; font-size: 12px; }
#jcal .tip ul { margin: 4px 0 4px 16px; padding: 0; font-size: 12px; }
#jcal .tip code { background: var(--muted); border-radius: 3px; padding: 0 3px;
  font-size: 11px; }
#jcal .tip a { color: var(--blue); }
#jcal .foot { margin-top: 10px; font-size: 11px; color: var(--muted-foreground); }
""".replace("@PXH", str(PXH))
_CALENDAR_CSS = re.sub(
    r"var\((--[a-z-]+)\)",
    lambda m: f"var({m.group(1)}, {_CALENDAR_FALLBACKS[m.group(1)]})",
    _CALENDAR_CSS,
)


def md_lite_html(text: str) -> str:
    """The md-lite renderer for descriptions: escape FIRST — every character
    html-escaped before the dialect's own transforms add tags (the manifest:
    a renderer must sanitize). The dialect: paragraphs, lists, inline code,
    bold, links (http/https/relative only)."""
    if not text:
        return ""
    esc = html_lib.escape(text)
    esc = re.sub(r"`([^`]+)`", r"<code>\1</code>", esc)
    esc = re.sub(r"\*\*([^*]+)\*\*", r"<b>\1</b>", esc)

    def _link(match):
        label, url = match.group(1), match.group(2)
        if not re.match(r"(https?://|\.?/)", url):
            return match.group(0)
        return f'<a href="{url}">{label}</a>'

    esc = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", _link, esc)
    out, in_list = [], False
    for line in esc.splitlines():
        stripped = line.strip()
        if stripped.startswith("- "):
            if not in_list:
                out.append("<ul>")
                in_list = True
            out.append(f"<li>{stripped[2:]}</li>")
        else:
            if in_list:
                out.append("</ul>")
                in_list = False
            if stripped:
                out.append(f"<p>{stripped}</p>")
    if in_list:
        out.append("</ul>")
    return "".join(out)


def load_holidays(cwd: Path, cfg: config.Config) -> tuple[dict, set]:
    """The three-tier holidays: (1) the team file [calendar] holidays_file —
    `holidays:` entries plus `working_days:` overrides (a transferred
    working day un-shades even a weekend); (2) the state calendar via the
    OPTIONAL `holidays` extra when [calendar] country is set — a missing
    extra degrades loudly, never a crash; (3) weekends are shaded by the
    renderer regardless. The file's names win over the library's."""
    out: dict = {}
    working: set = set()
    if cfg.calendar_holidays_file:
        path = Path(cfg.calendar_holidays_file)
        if not path.is_absolute():
            path = cwd / path
        try:
            data = YAML(typ="safe").load(path) or {}
        except (OSError, YAMLError) as exc:
            raise JearlessError(f"calendar holidays_file: {exc}") from exc
        for item in data.get("holidays") or []:
            out[datetime(item["date"].year, item["date"].month, item["date"].day)] = (
                item.get("name") or "holiday")
        for raw in data.get("working_days") or []:
            working.add(datetime(raw.year, raw.month, raw.day))
    if cfg.calendar_country:
        try:
            import holidays as holidays_lib
        except ImportError:
            print(
                "jear: [calendar] country is set but the `holidays` package is not "
                "installed — pip install 'jearless[calendar]'; the state-holiday "
                "tier is skipped (weekends and the file still apply)",
                file=sys.stderr,
            )
            return out, working
        year = datetime.now().year
        cal = holidays_lib.country_holidays(cfg.calendar_country, years=[year - 1, year, year + 1])
        for day, name in cal.items():
            day_dt = datetime(day.year, day.month, day.day)
            if day_dt not in working:
                out.setdefault(day_dt, name)
    return out, working


def render(rows: list[dict], week_start: datetime, start_weekday: int,
           holidays: dict | None = None, working: set | None = None,
           participants: dict | None = None, tz_label: str = "UTC") -> str:
    """The pure renderer: export-style rows in, the calendar html out.
    Offline and deterministic — tests drive this directly. The rows' times
    are already in the display frame (the conversion happens upstream)."""
    holidays = holidays or {}
    working = working or set()
    participants = participants or {}
    days = [week_start + timedelta(days=i) for i in range(7)]
    day_set = {d.date() for d in days}

    blocks = []
    for row in rows:
        a, b = _dt(row.get("taken_at")), _dt(row.get("merged_at"))
        if not (a and b):
            continue
        key = f"{row['project']}/{row['id']}"
        summary = row["summary"].split(":")[0].split("—")[0].strip()[:44]
        who = ", ".join(participants.get((row["project"], row["id"]), []))
        blocks.append((a, b, key, summary, row.get("description") or "",
                       row.get("story_points"), who))
    blocks.sort()

    mins = []
    for (a, b, key, summary, desc, pts, who) in blocks:
        if a.date() in day_set:
            m0 = a.hour * 60 + a.minute
            m1 = (b.hour * 60 + b.minute) if b.date() == a.date() else 24 * 60
            mins.extend([m0 - PAD_MIN, m1 + PAD_MIN])
    lo = max(0, (min(mins) // 60) * 60) if mins else 0
    hi = min(24 * 60, ((max(mins) + 59) // 60) * 60) if mins else 24 * 60
    hours = list(range(lo // 60, (hi + 59) // 60))
    week_label = f"{DAY_NAMES[start_weekday]} {week_start.strftime('%d.%m')} … {days[-1].strftime('%d.%m')}"

    head = '<div class="head"></div>' + "".join(
        f'<div class="head{"" if d.weekday() < 5 else " wend"}">'
        f'{DAY_NAMES[d.weekday()]} {d.strftime("%d.%m")}'
        + (f'<span class="hol">{holidays[d]}</span>'
           if d in holidays and d not in working else "")
        + "</div>" for d in days)
    body = ('<div class="gut">' + "".join(
        f'<div class="gut-h">{h:02d}:00</div>' for h in hours) + '</div>')
    for d in days:
        # the working override wins (task tooling/100): a transferred day is a
        # workday — no holiday name, no shading, even on a weekend
        hol = d in holidays and d not in working
        wend = d.weekday() >= 5 and not hol
        cls = "day" + (" wend" if wend else "") + (" hol" if hol else "")
        body += (f'<div class="{cls}" style="height:{(hi - lo) / 60 * PXH:.0f}px">'
                 + ('<div class="hl"></div>' * len(hours)))
        for (a, b, key, summary, desc, pts, who) in blocks:
            if a.date() != d.date():
                continue
            m0 = a.hour * 60 + a.minute
            dur = max(20, (b - a).total_seconds() / 60)
            ovf = " ⏵" if b.date() != d.date() else ""
            if b.date() != d.date():
                dur = min(dur, (24 * 60) - m0)
            idx = sum(ord(ch) for ch in key) % 4
            top = (m0 - lo) / 60 * PXH
            hgt = max(dur / 60 * PXH, 18)
            tip = md_lite_html(desc) if desc else (
                "<p>(no description yet — `jear describe` writes one)</p>")
            body += (f'<div class="blk" style="top:{top:.0f}px;height:{hgt:.0f}px;'
                     f'border-color:{_PALETTE[idx]};background:{_PALETTE[idx]}33">'
                     f'<b>{key}</b>{ovf}<span class="chip">{pts or ""}pt</span>'
                     f'<i>{html_lib.escape(summary)}</i>'
                     f'<div class="tip"><h4>{key} · {pts or "?"}pt</h4>'
                     f'<p class="when">time: {a.strftime("%H:%M")}–{b.strftime("%H:%M")}{ovf} ({html_lib.escape(tz_label)})</p>'
                     f'<p class="who">who: {html_lib.escape(who)}</p>{tip}</div></div>')
        body += "</div>"

    axis_note = (f"axis {lo // 60:02d}:{lo % 60:02d}–{hi // 60:02d}:{hi % 60:02d} "
                 f"{html_lib.escape(tz_label)} "
                 "(auto-envelope — the data draws its own window)")
    return (f'<h3>{week_label} '
            f'<span class="utc">{axis_note}</span></h3>'
            f'<div class="cal">{head}{body}</div>')


def _dt(s: str | None) -> datetime | None:
    return datetime.fromisoformat(s) if s else None


def run(cwd: Path, date: str | None = None, start: str | None = None,
        output: str | None = None, remote: str = "origin",
        tz: str = "local") -> int:
    """The cli entry. The week renders from the join (the export rows) and
    the report attribution; the fetch is best effort — offline the view is
    as fresh as the last fetch, said aloud. The output is stdout by
    default; a path is the human's conscious choice (tooling/76).

    The display frame (task tooling/107): the recorded UTC times convert to
    the target zone's wall time before rendering — 'local' (the computer's
    zone) by default, --tz pins anything ('UTC', 'UTC+03', IANA names).
    The recorded data stays UTC untouched; the header names the frame."""
    from jearless import export as export_mod
    from jearless import report as report_mod
    from jearless import tzspec

    cfg = config.load(cwd)
    start = start or cfg.calendar_start
    if start not in ("mon", "sun"):
        raise JearlessError('start must be "mon" or "sun"')
    start_weekday = 0 if start == "mon" else 6
    try:
        day = datetime.fromisoformat(date) if date else datetime.now()
    except ValueError as exc:
        raise JearlessError(f"--date: {exc}") from exc
    week_start = day - timedelta(days=(day.weekday() - start_weekday) % 7)
    tzobj = tzspec.resolve(tz)

    try:
        gitwrap.run(["fetch", "--quiet", remote], cwd)
    except gitwrap.GitError as exc:
        print(f"jear: cannot fetch '{remote}' — the calendar is as fresh as "
              f"the last fetch ({exc})", file=sys.stderr)
    rows = export_mod._rows(cwd, cfg, remote)
    for row in rows:
        for field in ("taken_at", "merged_at"):
            when = _dt(row.get(field))
            if when:
                row[field] = tzspec.to_zone(when, tzobj).isoformat()
    refs = cfg.integration_refs(cwd, remote)
    first_sha, _branch, _ret, _tot, _fix = report_mod._task_merges(cwd, cfg, None, refs)
    participants: dict[tuple[str, int], list[str]] = {}
    for key, sha in first_sha.items():
        try:
            names = gitwrap.lines(
                ["log", f"{sha}^2", "--not", f"{sha}^1", "--format=%aN"], cwd)
        except gitwrap.GitError:
            names = []
        participants[key] = [n for n, _c in Counter(names).most_common()]

    holidays, working = load_holidays(cwd, cfg)
    html = render(rows, week_start, start_weekday, holidays, working, participants,
                  tz_label=tz)
    html = ('<div id="jcal"><style>' + _CALENDAR_CSS + "</style>"
            f'<h2>jearless — календарь-неделька (times in {html_lib.escape(tz)}, '
            'recorded as UTC by git/forge)</h2>'
            + html +
            '<div class="foot">Блок = задача от <b>taken</b> до <b>merged</b> — '
            'времена событий в выбранном фрейме (запись — всегда UTC): отметки '
            'событий, не «часы работы человека». Ось — авто-огибающая по данным. '
            'Hover: поинты, участники, md-lite описание. Выходные затемнены; '
            'праздники — [calendar] holidays_file (команда) и/или country '
            '(опциональный пакет holidays). ⏵ — интервал уходит за полночь.</div></div>')
    if output:
        Path(output).write_text(html, encoding="utf-8")
        print(f"calendar -> {output}")
    else:
        sys.stdout.write(html)
    return 0
