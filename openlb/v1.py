"""Leaderboard v1: reader outputs in a pull request, scored by CI with the pinned heocr-bench.

A PR adds exactly one file ``entries/<set>/<slug>.json`` in the ``heocr.submission.v1`` format. The check reads it from Git
objects (the PR is never checked out or run), validates the shape and the unit roster, and scores it. After a merge, the
board job rescores every entry and rewrites ``board/rows-v1.json``, which the site builder turns into the page."""

import argparse
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile



class Refused(ValueError):
    """A submission problem the submitter can read and fix."""

MAX_BYTES = 25_000_000
ENTRY = re.compile(r"entries/([a-z0-9-]+)/([a-z0-9][a-z0-9.-]{0,95})\.json")
ROWS = Path("board/rows-v1.json")
ROWS_SCHEMA = "heocr.board-rows.v1"


def git(*args, cwd=None):
    return subprocess.check_output(("git", *args), cwd=cwd)


def slug(reader):
    """The file name a reader's entry must have: its name and version, lower case, ``[a-z0-9.-]``."""
    text = re.sub(r"[^a-z0-9.]+", "-", f"{reader['name']}-{reader['version']}".lower()).strip("-.")
    return text[:96]


def bench():
    from heocr_bench import submission

    return submission


def check_file(relative, data, *, data_dir=None):
    """Validate one entry's bytes and path; return its board row. Raises ``Refused`` with a message for the submitter."""
    match = ENTRY.fullmatch(relative)
    if not match:
        raise Refused("Expected the path entries/<set>/<name-version>.json with lower-case letters, digits, dots and hyphens")
    if len(data) > MAX_BYTES:
        raise Refused(f"The file is larger than {MAX_BYTES // 1_000_000} MB")
    module = bench()
    with tempfile.TemporaryDirectory(prefix="entry-") as folder:
        path = Path(folder) / "entry.json"
        path.write_bytes(data)
        try:
            value, _ = module.load(path)
            module.check(value)
            if value["set"] != match.group(1):
                raise ValueError(f"The file is under {match.group(1)} but its set is {value['set']}")
            if slug(value["reader"]) != match.group(2):
                raise ValueError(f"The file name must be {slug(value['reader'])}.json for this reader name and version")
            return module.score(path, data_dir)
        except (ValueError, KeyError) as error:
            raise Refused(str(error)) from None


def check_pr(base, head, *, cwd=None, data_dir=None):
    if any(not re.fullmatch(r"[0-9a-f]{40}", commit) for commit in (base, head)):
        raise Refused("Expected the base and head commit IDs")
    changes = git("diff", "--no-ext-diff", "--name-status", "--no-renames", "-z", f"{base}...{head}", "--", cwd=cwd).split(b"\0")
    if len(changes) != 3 or changes[0] != b"A":
        raise Refused("A submission PR must add exactly one entry file and change nothing else (.github/ included)")
    relative = changes[1].decode("utf-8")
    if git("ls-tree", base, "--", relative, cwd=cwd):
        raise Refused("An entry for this reader and version already exists; use a new version for a new run")
    if not git("ls-tree", head, "--", relative, cwd=cwd).startswith(b"100644 blob "):
        raise Refused("The entry must be a regular, non-executable file")
    obj = f"{head}:{relative}"
    if int(git("cat-file", "-s", obj, cwd=cwd)) > MAX_BYTES:
        raise Refused(f"The file is larger than {MAX_BYTES // 1_000_000} MB")
    return relative, check_file(relative, git("cat-file", "blob", obj, cwd=cwd), data_dir=data_dir)


def build_rows(root=".", *, data_dir=None):
    """Score every entry under ``entries/``; rows sorted by set, then headline value (lower error first), then name."""
    root = Path(root)
    rows = []
    for path in sorted((root / "entries").glob("*/*.json")):
        relative = path.relative_to(root).as_posix()
        row = check_file(relative, path.read_bytes(), data_dir=data_dir)
        row["entry"] = relative
        rows.append(row)
    rows.sort(key=lambda r: (r["set"], r["headline"]["value"] is None, r["headline"]["value"] or 0, r["reader"]["name"]))
    scorers = {(r["scorer"]["package"], r["scorer"]["version"]) for r in rows}
    return {"schema": ROWS_SCHEMA, "scorers": sorted(scorers), "rows": rows}


def summary(relative, row):
    head = row["headline"]
    lines = [f"Entry {relative}", f"Reader: {row['reader']['name']} {row['reader']['version']} ({row['reader']['type']}, "
             f"{row['reader']['weights']} weights)", f"Set: {row['set']}", f"Scorer: {row['scorer']['package']} {row['scorer']['version']}",
             f"Submission digest: {row['submission_sha256']}",
             f"Headline {head['metric']} ({head['view']}): {head['value']:.4%}" if head["value"] is not None else "Headline: none"]
    return "\n".join(lines)


def main(argv=None):
    parser = argparse.ArgumentParser(prog="openlb.v1")
    sub = parser.add_subparsers(dest="action", required=True)
    pr = sub.add_parser("check-pr", help="validate and score a submission PR from Git objects")
    pr.add_argument("--base", required=True)
    pr.add_argument("--head", required=True)
    pr.add_argument("--data", type=Path)
    build = sub.add_parser("build", help="score every entry and write board/rows-v1.json")
    build.add_argument("--data", type=Path)
    build.add_argument("--check", action="store_true", help="fail if the committed rows differ from the rescored ones")
    args = parser.parse_args(argv)
    try:
        if args.action == "check-pr":
            relative, row = check_pr(args.base, args.head, data_dir=args.data)
            print(summary(relative, row))
            return 0
        text = json.dumps(build_rows(".", data_dir=args.data), ensure_ascii=False, indent=1, sort_keys=True) + "\n"
        if args.check:
            if not ROWS.is_file() or ROWS.read_text(encoding="utf-8") != text:
                print("board/rows-v1.json differs from the rescored entries", file=sys.stderr)
                return 1
            return 0
        ROWS.parent.mkdir(exist_ok=True)
        ROWS.write_text(text, encoding="utf-8")
        print(f"wrote {ROWS} with {text.count(chr(34) + 'entry' + chr(34))} rows")
        return 0
    except Refused as error:
        print(f"Refused: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
