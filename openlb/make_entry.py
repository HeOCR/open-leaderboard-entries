"""Turn a heocr-bench submission directory (``<unit>.txt`` files and ``metadata.json``) into a v1 entry file.

    python -m openlb.make_entry --dir OUT --set p-mod-open-v0 --type open --settings 'exact command and settings' [--url https://...]

The reader name, version, license and weights come from ``metadata.json``. The file lands in ``entries/<set>/<name-version>.json``."""
import argparse
import json
from pathlib import Path

from .v1 import slug


def make(directory, set_id, reader_type, settings, url=None):
    directory = Path(directory)
    meta = json.loads((directory / "metadata.json").read_text(encoding="utf-8"))
    reader = {"name": meta["reader"], "version": meta["version"], "license": meta["license"],
              "weights": meta["weights"], "type": reader_type}
    if url:
        reader["url"] = url
    if meta.get("params"):
        reader["params"] = meta["params"]
    predictions = {path.stem: path.read_text(encoding="utf-8") for path in sorted(directory.glob("*.txt"))}
    return {"schema": "heocr.submission.v1", "set": set_id, "reader": reader, "settings": settings,
            "text_format": meta.get("text_format", "plain"), "predictions": predictions}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dir", type=Path, required=True)
    parser.add_argument("--set", dest="set_id", required=True)
    parser.add_argument("--type", dest="reader_type", required=True, choices=("open", "free-closed", "paid"))
    parser.add_argument("--settings", required=True)
    parser.add_argument("--url")
    parser.add_argument("--root", type=Path, default=Path("."))
    args = parser.parse_args(argv)
    entry = make(args.dir, args.set_id, args.reader_type, args.settings, args.url)
    target = args.root / "entries" / args.set_id / f"{slug(entry['reader'])}.json"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(entry, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(target)


if __name__ == "__main__":
    main()
