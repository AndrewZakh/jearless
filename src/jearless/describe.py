"""describe: set or replace a task's markdown description — the md-lite
write path (task tooling/89). The field reads everywhere already (the CSV
export, find) but nothing wrote it. The estimation discipline says the
description grows while the task is in flight, so the command replaces the
whole text each time: author it in a file, hand the file over. Light
markdown only — paragraphs, lists, inline code, links (the manifest's
md-lite dialect); the tool never parses or sanitizes it beyond the
whitespace normalization. The mutation rides the forge like every registry
edit; the human merges (nothing automatic writes to main).
"""

import sys
from pathlib import Path

from jearless import config, forge, gitwrap, registry
from jearless.errors import JearlessError


def describe(
    cwd: Path,
    project: str,
    num: int,
    file: str | None = None,
    remote: str = "origin",
) -> int:
    reg = registry.load(cwd)
    task = next((t for t in reg.all() if (t.project, t.id) == (project, num)), None)
    if task is None:
        raise JearlessError(f"{project}/{num}: no such task in the registry")
    reg_path = reg.path
    if reg_path is None:
        raise JearlessError("the registry file is not resolved — nothing to edit")
    if not file:
        raise JearlessError("the description needs a home: --file PATH, or --file - for stdin")
    raw = sys.stdin.read() if file == "-" else Path(file).read_text(encoding="utf-8")
    description = registry.normalize_description(raw)

    yaml = registry.writer()  # the house emitter: comments, 80 columns (task tooling/83)
    data = yaml.load(reg_path)
    if project not in data.get("tasks", {}):
        raise JearlessError(
            f"{project}/{num}: the task lives outside the live registry (an archive?) — "
            "describe edits the live registry only"
        )
    entry = next(e for e in data["tasks"][project] if e["id"] == num)
    entry["description"] = registry.as_description(description)
    registry.dump_emitted(yaml, data, reg_path)

    gitwrap.run(["add", str(reg_path)], cwd)
    if description:
        print(f"{project}/{num} described — {len(description.splitlines())} line(s) of md-lite")
    else:
        print(f"{project}/{num} — the description cleared")
    cfg = config.load(cwd)
    forge.registry_pr(
        cwd,
        files=[str(reg_path)],
        branch=f"registry/{project}/{num}-described",
        title=f"tasks.yml: {project}/{num} — the description",
        body=(
            f"{project}/{num}: the description (md-lite)\n\n"
            "(the registry mutation rides the forge — task tooling/53)"
        ),
        label="registry",
        base=cfg.trunk_ref,
        trunk=cfg.trunk_ref,
    )
    return 0
