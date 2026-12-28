#!/usr/bin/env python3
"""Keep the plan honest. TODO.md is the source; STATUS.md is generated from it.

  python3 scripts/status.py            write STATUS.md
  python3 scripts/status.py due 4.1    carry-overs and bugs that sub-phase 4.1 must close
  python3 scripts/status.py check      fail on skipped carry-overs or bugs, unreadable
                                       TODO.md rows and untracked TODOs in the code
"""
import datetime as dt
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CODE_DIRS = ("backend/", "frontend/src/", "frontend/e2e/")
CODE_EXT = (".py", ".js", ".jsx", ".ts", ".tsx", ".css")
TASK = re.compile(r"^- \[( |x|X|~)\]\s+\**(\d+\.\d+)\**\s+(.*)$")
PHASE = re.compile(r"^###\s+Phase\s+(\d+)\s*:?\s*(.*)$")
MARKER = re.compile(r"\b(TODO|FIXME|TBD|HACK|XXX)\b")
TRACKED = re.compile(r"\b(CO|BUG)-(\d+)")
ROW_ID = re.compile(r"(CO|BUG)[-_ ]?(\d+)", re.I)
LOOSE_ID = re.compile(r"^[\s|*`_~+-]*(?:\[.\]\s*)?[*`_~]*(CO|BUG)[-_ ]?(\d+)\b", re.I)
REGISTERS = {"carry-over register": "CO", "bugs": "BUG"}
COLUMNS = {"CO": 7, "BUG": 5}


def key(sub):
    a, b = sub.split(".")
    return int(a), int(b)


def git(*args):
    r = subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True)
    return r.stdout.strip() if r.returncode == 0 else ""


def files():
    out = git("-c", "core.quotepath=false", "ls-files", "--cached", "--others", "--exclude-standard")
    return [f for f in out.splitlines() if (ROOT / f).is_file()]


def make_id(m):
    return f"{m[1].upper()}-{int(m[2]):03d}"


def split_row(line):
    """Cells of a Markdown table row. Spacing is free, and a pipe inside a cell is written \\|."""
    line = line.strip()
    line = line[1:] if line.startswith("|") else line
    line = re.sub(r"(?<!\\)\|$", "", line)
    return [c.strip().replace("\\|", "|") for c in re.split(r"(?<!\\)\|", line)]


def plain(cell):
    return cell.strip("*`_~ ")


def parse():
    """Return phases, tasks, carry-overs, bugs, unreadable lines and IDs listed under Blocked."""
    text = (ROOT / "TODO.md").read_text(encoding="utf-8")
    # Blank out comments but keep line numbers.
    text = re.sub(r"<!--.*?-->", lambda m: "\n" * m[0].count("\n"), text, flags=re.S)
    phases, tasks, rows, loose, blocked = {}, {}, {"CO": [], "BUG": []}, [], set()
    unreadable, current, section = [], None, ""
    for n, line in enumerate(text.splitlines(), 1):
        if line.startswith("## "):
            section = line[3:].strip().lower()
        if section.startswith("blocked"):
            blocked.update(make_id(m) for m in TRACKED.finditer(line))
        cells = split_row(line)
        row_id = ROW_ID.fullmatch(plain(cells[0])) if len(cells) > 1 else None
        if m := PHASE.match(line):
            current = int(m[1])
            phases[current] = m[2].strip()
        elif m := TASK.match(line):
            tasks[m[2]] = (m[1].lower(), m[3].strip())
        elif row_id:
            cells[0] = make_id(row_id)
            cells[-1] = cells[-1].strip("*`_~ ")
            if len(cells) > 4:
                cells[3] = plain(cells[3])  # Target
            rows[row_id[1].upper()].append(cells)
        elif m := LOOSE_ID.match(line):
            loose.append((n, make_id(m)))
        elif (
            section in REGISTERS
            and line.strip().startswith("|")
            and plain(cells[0]).lower() != "id"
            and not all(re.fullmatch(r":?-*:?", c) for c in cells)
        ):
            unreadable.append(f"TODO.md:{n}: row has no {REGISTERS[section]}-NNN id")
    known = {r[0] for r in rows["CO"] + rows["BUG"]}
    unreadable += [
        f"TODO.md:{n}: {i} is not a table row, write it as a row in its register"
        for n, i in loose if i not in known
    ]
    return phases, tasks, rows["CO"], rows["BUG"], unreadable, blocked


def is_open(row):
    return not row[-1].lower().startswith("done")


def kind(row):
    return row[0].split("-")[0]


def well_formed(row):
    return len(row) == COLUMNS[kind(row)]


def due(sub):
    _, _, carry, bugs, unreadable, _ = parse()

    def is_due(r):
        if not (well_formed(r) and is_open(r)):
            return False
        if r[3].lower() == "now":
            return True
        return bool(re.fullmatch(r"\d+\.\d+", r[3])) and key(r[3]) <= key(sub)

    rows = [r for r in carry + bugs if is_due(r)]
    bad = unreadable + [r[0] for r in carry + bugs if not well_formed(r) and (kind(r) == "CO" or is_open(r))]
    if bad:
        print("WARNING: TODO.md has rows this list can't read. Run `make status-check` and fix them first.")
    if not rows:
        print(f"No carry-overs or bugs due for {sub}.")
        return
    print(f"{len(rows)} item(s) MUST be closed in {sub}:")
    for r in rows:
        if kind(r) == "CO":
            print(f"  {r[0]} [{r[1]}, found in {r[2]}, due {r[3]}] {r[4]} -> done when: {r[5]}")
        else:
            print(f"  {r[0]} [bug, due {r[3]}, {r[4]}] {r[1]} -> {r[2]}")


def problems():
    _, tasks, carry, bugs, bad, blocked = parse()
    known = {r[0] for r in carry + bugs}
    for r in carry + bugs:
        old_done_bug = kind(r) == "BUG" and len(r) == 4 and not is_open(r)
        if old_done_bug or (well_formed(r) and not is_open(r)):
            continue
        if not well_formed(r):
            hint = "write a pipe inside a cell as \\|"
            if kind(r) == "BUG" and len(r) == 4:
                hint = "add the Target column before Status"
            bad.append(f"{r[0]}: row has {len(r)} columns, needs {COLUMNS[kind(r)]} ({hint})")
            continue
        # A bug waiting for a decision may outlive its target, but only if the question is written down.
        if kind(r) == "BUG" and r[-1].lower().startswith("blocked"):
            if r[0] not in blocked:
                bad.append(f"{r[0]}: marked blocked, but its question is not under '## Blocked'")
            continue
        target = r[3]
        if target.lower() == "now":
            bad.append(f"{r[0]}: must be closed now")
        elif target.lower().startswith("backlog"):
            if "approved" not in target.lower():
                bad.append(f"{r[0]}: moved to backlog without approval")
        elif target not in tasks:
            bad.append(f"{r[0]}: target '{target}' is not a sub-phase in the plan")
        elif tasks[target][0] == "x":
            bad.append(f"{r[0]}: still open, but its target {target} is marked done")
    for f in files():
        if f.startswith(CODE_DIRS) and f.endswith(CODE_EXT) and "/migrations/" not in f:
            lines = (ROOT / f).read_text(encoding="utf-8", errors="ignore").splitlines()
            for n, line in enumerate(lines, 1):
                if not MARKER.search(line):
                    continue
                ids = [make_id(m) for m in TRACKED.finditer(line)]
                if not ids:
                    bad.append(f"{f}:{n}: untracked marker, add it to TODO.md and tag it CO-NNN")
                bad += [f"{f}:{n}: {i} has no row in TODO.md" for i in ids if i not in known]
    return bad


def model_rows(tasks):
    rows = []
    for s in sorted(tasks, key=key):
        mark, title = tasks[s]
        want = re.search(r"\{(opus|sonnet)\}", title)
        used = re.search(r"model:\s*(\w+)", title)
        name = re.sub(r"\s*\{(opus|sonnet)\}|\s*\(.*\)\s*$", "", title)
        rows.append((s, name, mark, want[1] if want else "-", used[1] if used else "-"))
    return rows


def model_section(tasks):
    rows = model_rows(tasks)
    out = []
    todo = [r for r in rows if r[2] != "x"]
    if todo:
        s, name, _, want, _ = todo[0]
        out += [f"**Next: {s} {name}: run `/model {want if want != '-' else 'sonnet'}`**", ""]
    out += ["| Sub-phase | Task | Recommended | Built with | Done |", "|---|---|---|---|---|"]
    out += [f"| {s} | {n} | {w} | {u} | {'yes' if m == 'x' else 'no'} |" for s, n, m, w, u in rows]
    review = [s for s, _, m, w, u in rows if m == "x" and w == "opus" and u != "opus"]
    if review:
        out += ["", f"Worth an Opus review (`/model-review`): {', '.join(review)}"]
    return out


def update_readme(tasks):
    path = ROOT / "README.md"
    if not path.is_file():
        return
    start, end = "<!-- models:start -->", "<!-- models:end -->"
    text = path.read_text(encoding="utf-8")
    if start in text and end in text:
        head, rest = text.split(start, 1)
        tail = rest.split(end, 1)[1]
        body = "\n".join(model_section(tasks))
        path.write_text(f"{head}{start}\n{body}\n{end}{tail}", encoding="utf-8")


def write_status():
    phases, tasks, carry, bugs, _, _ = parse()
    update_readme(tasks)
    done = sum(1 for s, _ in tasks.values() if s == "x")
    pct = lambda d, t: f"{round(100 * d / t)}%" if t else "-"
    out = [
        "# STATUS",
        "",
        "Generated by `make status` from TODO.md and git. Do not edit by hand.",
        f"Updated: {dt.datetime.now():%Y-%m-%d %H:%M}",
        "",
        f"**Overall: {done}/{len(tasks)} sub-phases done ({pct(done, len(tasks))})**",
        "",
        "| Phase | Name | Done | Progress | Left | Open carry-overs |",
        "|---|---|---|---|---|---|",
    ]
    for p in sorted(phases):
        mine = sorted((s for s in tasks if key(s)[0] == p), key=key)
        d = [s for s in mine if tasks[s][0] == "x"]
        left = ", ".join(s for s in mine if s not in d) or "none"
        co = sum(1 for r in carry if len(r) >= 7 and is_open(r) and r[3].split(".")[0] == str(p))
        out.append(f"| {p} | {phases[p]} | {len(d)}/{len(mine)} | {pct(len(d), len(mine))} | {left} | {co} |")
    out += ["", "## Models", ""] + model_section(tasks)
    for title, rows in (("Open carry-overs", carry), ("Open bugs", bugs)):
        opened = [r for r in rows if is_open(r)]
        out += ["", f"## {title} ({len(opened)})", ""]
        out += [f"- {' | '.join(r)}" for r in opened] or ["none"]
    tracked = [f for f in files() if f != "STATUS.md" and not f.startswith("docs/archive/")]
    out += ["", f"## Files ({len(tracked)})", "", "| File | Lines | Last changed by |", "|---|---|---|"]
    changed = set(git("diff", "--name-only", "HEAD").splitlines())
    for f in tracked:
        lines = len((ROOT / f).read_text(encoding="utf-8", errors="ignore").splitlines())
        last = "this change" if f in changed else git("log", "-1", "--format=%s", "--", f) or "this change"
        out.append(f"| `{f}` | {lines} | {last.replace('|', '/')} |")
    (ROOT / "STATUS.md").write_text("\n".join(out) + "\n", encoding="utf-8")
    print("STATUS.md updated")


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "write"
    if cmd == "write":
        write_status()
    elif cmd == "due" and len(sys.argv) > 2 and re.fullmatch(r"\d+\.\d+", sys.argv[2]):
        due(sys.argv[2])
    elif cmd == "check":
        found = problems()
        print("\n".join(found) if found else "status check passed")
        sys.exit(1 if found else 0)
    else:
        sys.exit(__doc__)
