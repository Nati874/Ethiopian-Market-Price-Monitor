"""Member 6 / Miraj. Run python check_recovery.py [runs/TIMESTAMP].
The default reads the tracked integration evidence. WAL replays durable commits
after a crash. The dump separately supports recovery into a second database.
Coverage is limited to reported observations. Never infer a zero food price
from a market without a quote or expose database passwords in evidence.
"""
import json
import sys
from pathlib import Path


def verify(folder):
    def read(name):
        return json.loads((folder / (name+".json")).read_text(encoding="utf8"))
    original = read("original")
    if original != read("restored"):
        raise ValueError("Restored counts or ordered case history differ")
    counts, history = original
    if counts["observation"] != 66125 or counts["monthly"] != 66125:
        raise ValueError("Incomplete snapshot")
    if len(history) != counts["cases"] or counts["audit"] < 1:
        raise ValueError("No complete review evidence")
    def walk(node):
        yield node
        for child in node.get("Plans", []):
            yield from walk(child)
    for name in ("before","after"):
        result = read(name)
        if result["Plan"]["Actual Rows"] != 12:
            raise ValueError("Expected twelve history rows")
        scans = [n["Node Type"] for n in walk(result["Plan"]) if n.get("Relation Name")=="monthly"]
        if not scans:
            raise ValueError("Missing monthly access path")
        print(name, scans, result["Execution Time"], "ms")
    print("PASS matched counts, review history and both plans")


if __name__ == "__main__":
    verify(Path(sys.argv[1]) if len(sys.argv)>1 else Path("evidence"))
