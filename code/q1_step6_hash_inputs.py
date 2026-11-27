# -*- coding: utf-8 -*-
"""第6步：记录输入/代码/配置哈希（复跑前后各一次，用于证明输入未被改写）。"""
import hashlib
import json
import platform
import sys
from datetime import datetime
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]
from q1_io import INPUT_DIR as INPUT
FILES = ["Attachment 1. Heat No. 6B03205.xlsb", "Attachment 2. Heat No. 6B03206.xlsb",
         "Attachment 3. Heat No. 6B03270.xlsb", "Attachment 4. Heat No. 6B03271.xlsb",
         "Attachment 5. Heat No. 6C02057.xlsb", "Attachment 6. Heat No. 6C02058.xlsb",
         "Attachment 7. Heat No. 6C02059.xlsb", "Attachment 8. Heat No. 6C02060.xlsb",
         "Attachment 9. Heat No. 6C02107.xlsb", "Attachment 10. Heat No. 6C02108.xlsb"]
CODE = sorted(p.name for p in (BASE / "code").iterdir() if p.suffix in (".py", ".json"))


def h(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def main() -> int:
    tag = sys.argv[1] if len(sys.argv) > 1 else "before"
    out = {
        "tag": tag,
        "time": datetime.now().astimezone().isoformat(timespec="seconds"),
        "python": sys.version.split()[0],
        "platform": platform.platform(),
        "env": {k: __import__("os").environ.get(k) for k in
                ("PYTHONPATH", "OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS")},
        "inputs": {f: h(INPUT / f) for f in FILES},
        "code": {c: h(BASE / "code" / c) for c in CODE},
    }
    dest = BASE / "results" / "q1" / ("_step6_hashes_%s.json" % tag)
    if len(sys.argv) > 2:
        dest = Path(sys.argv[2]).resolve()
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    print("写出:", dest)
    print("输入哈希(前8):", {k[:12]: v[:8] for k, v in list(out["inputs"].items())[:2]}, "...")
    return 0


if __name__ == "__main__":
    sys.exit(main())
