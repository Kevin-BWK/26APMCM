# -*- coding: utf-8 -*-
"""问题一 · 第0步：冻结输入与运行入口。

只做读取与结构核查，不修改任何输入，不做重建，不运行 Q2/Q3。

验收口径（对应 docs/Q1_执行与验收清单.md 第0步）：
  1) 恰好十个指定工作簿；附件1 哈希匹配修正版；未读取旧压缩包/备份；
  2) 每炉 2051 列、2047 个严格递增的数值波长；逐炉行数与方案表一致，总计 13589；
  3) 两套网格按实际表头保留（本步不做任何重采样）；
  4) 65535 计数由本程序重算并与方案表逐项核对；
  5) 非有限数、负值、序号连续性作为记录输出。

用法：
    python code/q1_step0_freeze.py --output results/q1/<run_id>
路径一律相对“项目根目录”（本文件所在 code/ 的上一级）解析，不依赖当前工作目录。
"""
import argparse
import hashlib
import json
import os
import platform
import sys
from datetime import datetime
from pathlib import Path

from pyxlsb import open_workbook

# ---------------- 项目路径（相对项目根目录解析） ----------------
PROJECT_ROOT = Path(__file__).resolve().parents[1]
_input_path = Path(os.environ.get("APMCM_DATA_DIR", "data/raw"))
INPUT_DIR = (_input_path if _input_path.is_absolute() else PROJECT_ROOT / _input_path).resolve()

# ---------------- 方案给定的清单（显式，不递归） ----------------
# (附件号, 文件名, 数据行数, 网格, 来稿65535计数)
EXPECTED = [
    (1, "Attachment 1. Heat No. 6B03205.xlsb", 1479, "A", 0),
    (2, "Attachment 2. Heat No. 6B03206.xlsb", 1311, "A", 13),
    (3, "Attachment 3. Heat No. 6B03270.xlsb", 1413, "A", 0),
    (4, "Attachment 4. Heat No. 6B03271.xlsb", 1420, "A", 10),
    (5, "Attachment 5. Heat No. 6C02057.xlsb", 775, "B", 4168),
    (6, "Attachment 6. Heat No. 6C02058.xlsb", 1343, "B", 5805),
    (7, "Attachment 7. Heat No. 6C02059.xlsb", 1555, "B", 100),
    (8, "Attachment 8. Heat No. 6C02060.xlsb", 1373, "B", 326),
    (9, "Attachment 9. Heat No. 6C02107.xlsb", 1459, "B", 2110),
    (10, "Attachment 10. Heat No. 6C02108.xlsb", 1461, "B", 2273),
]
ATT1_SHA256 = "8c73aaefadb9c8d8c3f83b193d9b4583dcfdfb239446c69b7eacd4120820783c"
TOTAL_ROWS = 13589
N_COLS = 2051
N_WAV = 2047
DT = 0.5  # 题面给定，秒


def sha256_file(path: Path, chunk: int = 1 << 20) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while True:
            b = f.read(chunk)
            if not b:
                break
            h.update(b)
    return h.hexdigest()


def read_heat(path: Path):
    """返回 (header, 数据数组的行数, 统计)。逐行读取，不构造完整矩阵以免无谓内存。"""
    stats = {"nonfinite": 0, "negative": 0, "sat_all": 0, "sat_spectra": 0,
             "sat_gas": 0, "sat_seq": 0, "n_rows": 0, "seq_ok": True,
             "seq_first": None, "seq_last": None}
    with open_workbook(str(path)) as wb:
        sheet_name = wb.sheets[0]
        with wb.get_sheet(1) as sh:
            it = sh.rows()
            header_cells = next(it)
            ncols = len(header_cells)
            header = [None] * ncols
            for c in header_cells:
                if 0 <= c.c < ncols:
                    header[c.c] = c.v
            buf = [None] * ncols
            expected_seq = 1
            for row in it:
                for c in row:
                    if 0 <= c.c < ncols:
                        buf[c.c] = c.v
                stats["n_rows"] += 1
                seq = buf[0]
                if stats["seq_first"] is None:
                    stats["seq_first"] = seq
                stats["seq_last"] = seq
                if not isinstance(seq, (int, float)) or float(seq) != expected_seq:
                    stats["seq_ok"] = False
                expected_seq += 1
                for j in range(ncols):
                    v = buf[j]
                    if v is None:
                        stats["nonfinite"] += 1
                        continue
                    if isinstance(v, str):
                        stats["nonfinite"] += 1
                        continue
                    fv = float(v)
                    if fv != fv or fv in (float("inf"), float("-inf")):
                        stats["nonfinite"] += 1
                        continue
                    if fv < 0:
                        stats["negative"] += 1
                    if fv == 65535:
                        stats["sat_all"] += 1
                        if j == 0:
                            stats["sat_seq"] += 1
                        elif 1 <= j <= N_WAV:
                            stats["sat_spectra"] += 1
                        else:
                            stats["sat_gas"] += 1
                for j in range(ncols):
                    buf[j] = None
    return sheet_name, header, stats


def main() -> int:
    ap = argparse.ArgumentParser(description="Q1 第0步：冻结输入与运行入口（只读核查）")
    ap.add_argument("--output", required=True, help="结果目录，如 results/q1/<run_id>")
    args = ap.parse_args()

    out_dir = (PROJECT_ROOT / args.output).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    started = datetime.now().astimezone()
    run_id = out_dir.name

    failures, records = [], []

    # ---- 目录检查：只列顶层，确认没有多余/缺少 ----
    if not INPUT_DIR.is_dir():
        print("FAIL: 输入目录不存在: %s" % INPUT_DIR)
        return 2
    top_xlsb = sorted([p.name for p in INPUT_DIR.iterdir()
                       if p.is_file() and p.suffix.lower() == ".xlsb"])
    expected_names = [e[1] for e in EXPECTED]
    if len(top_xlsb) != len(expected_names) or set(top_xlsb) != set(expected_names):
        failures.append("顶层 .xlsb 清单与方案不一致：实际 %d 个，期望 %d 个；缺 %s；多 %s"
                        % (len(top_xlsb), len(expected_names),
                           sorted(set(expected_names) - set(top_xlsb)),
                           sorted(set(top_xlsb) - set(expected_names))))
    print("输入目录: %s" % INPUT_DIR)
    print("顶层 .xlsb: %d 个" % len(top_xlsb))

    for att, name, exp_rows, grid, exp_sat in EXPECTED:
        path = INPUT_DIR / name
        if not path.is_file():
            failures.append("缺少文件: %s" % name)
            continue
        digest = sha256_file(path)
        sheet, header, st = read_heat(path)
        wav = [v for v in header[1:] if isinstance(v, (int, float))]
        rec = {
            "attachment": att, "file": name, "sheet": sheet,
            "size_bytes": path.stat().st_size, "sha256": digest,
            "rows": st["n_rows"], "expected_rows": exp_rows,
            "rows_match": st["n_rows"] == exp_rows,
            "cols": len(header), "n_wav": len(wav),
            "wav_first": wav[0] if wav else None, "wav_last": wav[-1] if wav else None,
            "wav_strict_increasing": all(b > a for a, b in zip(wav, wav[1:])) if len(wav) > 1 else False,
            "grid": grid,
            "seq_ok": st["seq_ok"], "seq_first": st["seq_first"], "seq_last": st["seq_last"],
            "nonfinite": st["nonfinite"], "negative": st["negative"],
            "sat_spectra": st["sat_spectra"], "sat_gas": st["sat_gas"], "sat_seq": st["sat_seq"],
            "sat_all": st["sat_all"], "expected_sat": exp_sat,
            "sat_match": st["sat_all"] == exp_sat,
            "time_span_s": (st["n_rows"] - 1) * DT,
        }
        records.append(rec)

        # 逐项硬检查
        if len(header) != N_COLS:
            failures.append("%s：列数 %d ≠ %d" % (name, len(header), N_COLS))
        if len(wav) != N_WAV:
            failures.append("%s：数值波长数 %d ≠ %d" % (name, len(wav), N_WAV))
        if not rec["wav_strict_increasing"]:
            failures.append("%s：波长不是严格递增" % name)
        if not rec["rows_match"]:
            failures.append("%s：行数 %d ≠ 方案 %d" % (name, st["n_rows"], exp_rows))
        if not rec["seq_ok"]:
            failures.append("%s：序号不是 1..n 连续递增" % name)
        if st["nonfinite"]:
            failures.append("%s：存在非有限/非数值单元格 %d" % (name, st["nonfinite"]))
        if st["negative"]:
            failures.append("%s：存在负值 %d" % (name, st["negative"]))
        if st["sat_all"] != exp_sat:
            failures.append("%s：65535 计数 %d ≠ 来稿 %d（需先排查读取/统计口径）"
                            % (name, st["sat_all"], exp_sat))
        if att == 1 and digest != ATT1_SHA256:
            failures.append("附件1 哈希不匹配修正版：%s" % digest)

        print("  附件%-2d %-8s rows=%4d cols=%4d wav=%.3f–%.3f 递增=%s "
              "非有限=%d 负值=%d 65535(光谱)=%d 计数匹配=%s"
              % (att, sheet, st["n_rows"], len(header), rec["wav_first"], rec["wav_last"],
                 rec["wav_strict_increasing"], st["nonfinite"], st["negative"],
                 st["sat_spectra"], rec["sat_match"]))

    total_rows = sum(r["rows"] for r in records)
    if total_rows != TOTAL_ROWS:
        failures.append("总行数 %d ≠ %d" % (total_rows, TOTAL_ROWS))

    # 网格一致性：A 组与 B 组首末波长应各自一致
    grids = {}
    for r in records:
        grids.setdefault(r["grid"], set()).add((r["wav_first"], r["wav_last"]))
    for g, s in grids.items():
        if len(s) != 1:
            failures.append("网格 %s 内首末波长不一致: %s" % (g, sorted(s)))

    ended = datetime.now().astimezone()
    status = "PASS" if not failures else "FAIL"

    # ---- 产物：输入清单 + 结构核查表 + 运行清单 ----
    manifest = {
        "run_id": run_id,
        "purpose": "Q1 step0: freeze inputs and run entry",
        "project_root": str(PROJECT_ROOT),
        "input_dir": str(INPUT_DIR),
        "input_policy": "显式十个文件名，不递归、不读 _原始版本备份、不读 Data.7z",
        "expected_total_rows": TOTAL_ROWS,
        "actual_total_rows": total_rows,
        "attachment1_sha256_expected": ATT1_SHA256,
        "inputs": records,
        "grids": {g: sorted(list(s)) for g, s in grids.items()},
        "status": status,
        "failures": failures,
    }
    (out_dir / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")

    header_cols = ["attachment", "file", "sheet", "rows", "expected_rows", "rows_match",
                   "cols", "n_wav", "wav_first", "wav_last", "wav_strict_increasing", "grid",
                   "seq_ok", "nonfinite", "negative", "sat_spectra", "sat_gas", "sat_seq",
                   "sat_all", "expected_sat", "sat_match", "time_span_s", "sha256"]
    lines = [",".join(header_cols)]
    for r in records:
        lines.append(",".join(str(r[c]) for c in header_cols))
    (out_dir / "structure_audit.csv").write_text("\ufeff" + "\n".join(lines) + "\n", encoding="utf-8")

    run_manifest = {
        "run_id": run_id,
        "step": 0,
        "entry": "code/q1_step0_freeze.py",
        "command": "python code/q1_step0_freeze.py --output %s" % args.output,
        "cwd_at_launch": os.getcwd(),
        "python": sys.version.split()[0],
        "platform": platform.platform(),
        "libs": {"pyxlsb": _libver("pyxlsb")},
        "env": {k: os.environ.get(k) for k in
                ("PYTHONPATH", "OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS")},
        "started": started.isoformat(timespec="seconds"),
        "ended": ended.isoformat(timespec="seconds"),
        "elapsed_s": round((ended - started).total_seconds(), 1),
        "status": status,
        "artifacts": ["manifest.json", "structure_audit.csv", "run_manifest.json"],
    }
    (out_dir / "run_manifest.json").write_text(
        json.dumps(run_manifest, ensure_ascii=False, indent=2), encoding="utf-8")

    print("\n输出目录: %s" % out_dir)
    print("总行数: %d（期望 %d）" % (total_rows, TOTAL_ROWS))
    if failures:
        print("\n未通过项（%d）：" % len(failures))
        for f in failures:
            print("  - %s" % f)
    print("\n第0步验收: %s" % status)
    return 0 if status == "PASS" else 1


def _libver(name: str) -> str:
    try:
        mod = __import__(name)
        return getattr(mod, "__version__", "unknown")
    except Exception:
        return "not importable"


if __name__ == "__main__":
    sys.exit(main())
