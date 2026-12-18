"""Validate @dataainews carousel asset packages + build index.json.

Each YYYY-MM-DD/ folder should contain JPEG slides (1080x1350, 4:5),
a caption (caption.txt or caption.md, <=2200 chars), metadata.json
(parses, with story sources) or sources.md.

Historical folders are reported, not hard-failed: exit 0 unless
--strict is given and errors exist. Known historical issues
(2160x2700 slides, missing BRIEF first line, Follow @dataaimentor
CTA) are warnings so the archive stays honest without breaking CI.
"""
import argparse
import json
import os
import re
import sys
from pathlib import Path

DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def validate_package(folder):
    """Return (errors, warnings, info) for one date folder."""
    from PIL import Image

    folder = Path(folder)
    errors, warnings = [], []
    slides = sorted(folder.glob("*.jpg")) + sorted(folder.glob("*.jpeg"))
    if not slides:
        errors.append("no JPEG slides")
    odd_sizes = {}
    for slide in slides:
        try:
            with Image.open(slide) as im:
                if im.format != "JPEG":
                    errors.append(f"{slide.name}: not JPEG ({im.format})")
                elif im.size != (1080, 1350):
                    if im.size[0] * 5 == im.size[1] * 4:
                        odd_sizes.setdefault(im.size, []).append(slide.name)
                    else:
                        errors.append(
                            f"{slide.name}: {im.size[0]}x{im.size[1]} is not 4:5")
        except Exception as exc:
            errors.append(f"{slide.name}: unreadable ({exc})")
    for (w, h), names in sorted(odd_sizes.items()):
        warnings.append(f"{len(names)} slide(s) at {w}x{h} "
                        "(4:5 but not 1080x1350)")

    caption_path = next((folder / n for n in ("caption.txt", "caption.md")
                         if (folder / n).exists()), None)
    caption = ""
    if caption_path is None:
        errors.append("caption.txt/caption.md missing")
    else:
        caption = caption_path.read_text(encoding="utf-8", errors="replace")
        if len(caption) > 2200:
            errors.append(f"caption {len(caption)} chars exceeds 2200")
        first = caption.splitlines()[0] if caption.splitlines() else ""
        if "Comment BRIEF" not in first:
            warnings.append("caption first line is not the Comment BRIEF CTA")
        if "Follow @dataaimentor" in caption:
            warnings.append("caption funnels follows to @dataaimentor "
                            "(should be @dataainews)")

    metadata, sources_present = None, (folder / "sources.md").exists()
    metadata_path = folder / "metadata.json"
    if metadata_path.exists():
        try:
            metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
            stories = metadata.get("stories") or []
            if stories and all(s.get("sources") for s in stories):
                sources_present = True
            elif stories:
                warnings.append("some metadata stories lack source URLs")
        except Exception as exc:
            errors.append(f"metadata.json does not parse: {exc}")
    else:
        warnings.append("metadata.json missing")
    if not sources_present:
        errors.append("no sources present (metadata story sources or sources.md)")

    info = {
        "date": folder.name,
        "slides": [s.name for s in slides],
        "slide_count": len(slides),
        "caption_file": caption_path.name if caption_path else None,
        "caption_chars": len(caption),
        "cover_title": (metadata or {}).get("cover_title"),
        "story_count": len((metadata or {}).get("stories") or []),
        "errors": errors,
        "warnings": warnings,
    }
    return errors, warnings, info


def build_index(root="."):
    root = Path(root)
    packages = []
    for folder in sorted(p for p in root.iterdir()
                         if p.is_dir() and DATE_RE.match(p.name)):
        _, _, info = validate_package(folder)
        packages.append(info)
    return {"account": "@dataainews", "package_count": len(packages),
            "packages": packages}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", default=".")
    parser.add_argument("--strict", action="store_true",
                        help="exit 1 when any package has errors")
    parser.add_argument("--write-index", action="store_true",
                        help="write index.json at the repo root")
    parser.add_argument("--check-index", action="store_true",
                        help="exit 1 if index.json is missing or stale")
    args = parser.parse_args(argv)

    index = build_index(args.root)
    total_errors = total_warnings = 0
    for pkg in index["packages"]:
        total_errors += len(pkg["errors"])
        total_warnings += len(pkg["warnings"])
        status = "ERROR" if pkg["errors"] else ("WARN" if pkg["warnings"] else "OK")
        print(f"{pkg['date']}: {status} slides={pkg['slide_count']} "
              f"caption_chars={pkg['caption_chars']}")
        for err in pkg["errors"]:
            print(f"  ERROR: {err}")
        for warn in pkg["warnings"]:
            print(f"  warn: {warn}")
    print(f"\n{index['package_count']} packages, {total_errors} errors, "
          f"{total_warnings} warnings")

    index_path = Path(args.root) / "index.json"
    if args.write_index:
        index_path.write_text(json.dumps(index, ensure_ascii=False, indent=2)
                              + "\n", encoding="utf-8")
        print(f"Wrote {index_path}")
    if args.check_index:
        if not index_path.exists():
            print("index.json missing; run with --write-index")
            return 1
        current = json.loads(index_path.read_text(encoding="utf-8"))
        if current != index:
            print("index.json is stale; run scripts/validate_carousels.py "
                  "--write-index and commit it")
            return 1
        print("index.json up to date")
    if args.strict and total_errors:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
