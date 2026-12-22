"""blendscan: scan a folder of .blend files into a JSONL scene manifest.

usage:
    uv run python scripts/blendscan.py <blend_dir> <out.jsonl>

Opens each .blend headlessly (blender -b, thread-capped to 8 cores),
writes one JSONL line per file plus a summary line, and prints the
summary: 17 files, N ok, N failed (+ failed names).  The 938M-class
files (>= 500M) get a 300s timeout; the scan never aborts on a bad
file — it records the error line and moves on.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
from blagent.eido.reader import scan_folder, summary_line  # noqa: E402


def main() -> int:
    if len(sys.argv) != 3:
        print(__doc__)
        return 2
    summary = scan_folder(sys.argv[1], sys.argv[2])
    print(summary_line(summary))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
