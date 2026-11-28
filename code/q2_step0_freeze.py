# -*- coding: utf-8 -*-
"""Q2 第0步：输入与运行环境冻结。

产物：manifest.json（逐炉哈希/行列/字段/氧耗单调性/气体零段）、structure_audit.csv、run_manifest.json
用法：python code/q2_step0_freeze.py --output results/q2/<run_id>
"""
import argparse
import hashlib
import json
import platform
import sys
import time
from datetime import datetime
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import q2_io  # noqa: E402

PROJECT_ROOT = Path(__file__).resolve().parents[1]
EXPECTED_TOTAL_ROWS = 13589


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def zero_stats(g: np.ndarray) -> dict:
    z = g == 0
    lead = int(np.argmax(~z)) if (~z).any() else len(g)
    trail = int(np.argmax(~z[::-1])) if (~z).any() else len(g)
    runs, cur = [], 0
    for flag in z:
        if flag:
            cur += 1
        elif cur:
            runs.append(cur); cur = 0
    if cur:
        runs.append(cur)
    return {"zero_count": int(z.sum()), "zero_frac": float(z.mean()),
            "lead_zero": lead, "trail_zero": trail,
            "zero_runs": len(runs), "longest_zero_run": int(max(runs)) if runs else 0}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--output", required=True)
    args = ap.parse_args()
    out_dir = (PROJECT_ROOT / args.output).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    started = datetime.now().astimezone()

    records, rows_csv = [], []
    t_all = time.time()
    for heat, name in q2_io.FILES.items():
        t0 = time.time()
        path = q2_io.DATA / name
        d = q2_io.read_tail(heat)
        Y, co2, co = d["Y"], d["co2"], d["co"]
        dY = np.diff(Y)
        seq = d["seq"]
        rec = {
            "attachment": heat, "file": name, "size_bytes": path.stat().st_size,
            "sha256": sha256(path), "sheet": d["sheet"],
            "rows": int(len(Y)), "cols": int(len(d["header"])),
            "header_tail": [str(x) for x in d["header"][-3:]],
            "seq_first_last": [float(seq[0]), float(seq[-1])],
            "seq_ok": bool(np.all(np.diff(seq) == 1) and seq[0] == 1),
            "Y_min": float(np.nanmin(Y)), "Y_max": float(np.nanmax(Y)),
            "Y_monotone": bool(np.all(dY >= -1e-9)),
            "Y_negative_steps": int((dY < -1e-9).sum()),
            "Y_plateau_steps": int((np.abs(dY) < 1e-12).sum()),
            "Y_nan": int(np.isnan(Y).sum()),
            "co2": {**zero_stats(co2), "min": float(np.nanmin(co2)), "max": float(np.nanmax(co2)),
                    "nan": int(np.isnan(co2).sum()), "neg": int((co2 < 0).sum()),
                    "eq_65535": int((co2 == 65535).sum())},
            "co": {**zero_stats(co), "min": float(np.nanmin(co)), "max": float(np.nanmax(co)),
                   "nan": int(np.isnan(co).sum()), "neg": int((co < 0).sum()),
                   "eq_65535": int((co == 65535).sum())},
            "elapsed_s": round(time.time() - t0, 1),
        }
        records.append(rec)
        rows_csv.append([heat, name, rec["rows"], rec["cols"], rec["Y_monotone"],
                         rec["Y_negative_steps"], rec["Y_plateau_steps"],
                         rec["co2"]["zero_frac"], rec["co2"]["lead_zero"], rec["co2"]["longest_zero_run"],
                         rec["co"]["zero_frac"], rec["co"]["lead_zero"], rec["co"]["longest_zero_run"]])
        print("附件%2d: %d 行 %d 列 | Y %.1f..%.1f 单调=%s 平台 %d | CO2 零 %.1f%% 前导 %d | CO 零 %.1f%% 前导 %d"
              % (heat, rec["rows"], rec["cols"], rec["Y_min"], rec["Y_max"], rec["Y_monotone"],
                 rec["Y_plateau_steps"], 100 * rec["co2"]["zero_frac"], rec["co2"]["lead_zero"],
                 100 * rec["co"]["zero_frac"], rec["co"]["lead_zero"]))

    total_rows = sum(r["rows"] for r in records)
    att1 = next(r for r in records if r["attachment"] == 1)
    checks = {
        "files": len(records) == 10,
        "total_rows": total_rows == EXPECTED_TOTAL_ROWS,
        "attachment1_sha": att1["sha256"] == q2_io.ATT1_SHA,
        "all_cols_2051": all(r["cols"] == 2051 for r in records),
        "all_seq_ok": all(r["seq_ok"] for r in records),
        "all_monotone": all(r["Y_monotone"] for r in records),
        "no_nan_gas": all(r["co2"]["nan"] == 0 and r["co"]["nan"] == 0 for r in records),
        "no_negative_gas": all(r["co2"]["neg"] == 0 and r["co"]["neg"] == 0 for r in records),
        "no_65535_gas": all(r["co2"]["eq_65535"] == 0 and r["co"]["eq_65535"] == 0 for r in records),
    }

    # 环境与求解器
    env = {"python": sys.version.split()[0], "platform": platform.platform()}
    solver = {}
    try:
        import cvxpy as cp
        env["cvxpy"] = cp.__version__
        solver["installed"] = cp.installed_solvers()
        x = cp.Variable(2, nonneg=True)
        prob = cp.Problem(cp.Minimize(cp.sum_squares(x - np.array([1.0, -2.0]))))
        prob.solve(solver=cp.CLARABEL)
        solver["smoke"] = {"status": prob.status, "x": [float(v) for v in x.value]}
    except Exception as exc:      # noqa: BLE001
        solver["error"] = repr(exc)
    try:
        import clarabel
        env["clarabel"] = clarabel.__version__
    except Exception:             # noqa: BLE001
        env["clarabel"] = None
    env["numpy"] = np.__version__
    try:
        import scipy
        env["scipy"] = scipy.__version__
    except Exception:             # noqa: BLE001
        env["scipy"] = None

    manifest = {
        "step": 0, "purpose": "Q2 input and environment freeze",
        "project_root": str(PROJECT_ROOT), "input_dir": str(q2_io.DATA),
        "input_policy": "十炉显式清单；附件1 校验修正版哈希；不递归、不读备份、不读 Data.7z",
        "expected_total_rows": EXPECTED_TOTAL_ROWS, "actual_total_rows": total_rows,
        "checks": {k: bool(v) for k, v in checks.items()},
        "all_pass": bool(all(checks.values())),
        "environment": env, "solver": solver,
        "started": started.isoformat(timespec="seconds"),
        "ended": datetime.now().astimezone().isoformat(timespec="seconds"),
        "wall_s": round(time.time() - t_all, 1),
        "inputs": records,
    }
    (out_dir / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    with open(out_dir / "structure_audit.csv", "w", newline="", encoding="utf-8-sig") as fh:
        import csv
        w = csv.writer(fh)
        w.writerow(["heat", "file", "rows", "cols", "Y_monotone", "Y_negative_steps", "Y_plateau_steps",
                    "co2_zero_frac", "co2_lead_zero", "co2_longest_zero_run",
                    "co_zero_frac", "co_lead_zero", "co_longest_zero_run"])
        w.writerows(rows_csv)
    (out_dir / "run_manifest.json").write_text(json.dumps({
        "command": "python code/q2_step0_freeze.py --output " + args.output,
        "cwd": str(Path.cwd()), "output": str(out_dir),
        "solver_smoke_status": solver.get("smoke", {}).get("status"),
        "time": datetime.now().astimezone().isoformat(timespec="seconds"),
    }, ensure_ascii=False, indent=2), encoding="utf-8")

    print("\n检查项:", {k: bool(v) for k, v in checks.items()})
    print("总行数:", total_rows, "| 求解器:", env.get("cvxpy"), "/", env.get("clarabel"),
          "| 冒烟:", solver.get("smoke", {}).get("status"))
    print("第0步:", "PASS" if manifest["all_pass"] else "FAIL", "->", out_dir)
    return 0 if manifest["all_pass"] else 1


if __name__ == "__main__":
    sys.exit(main())
