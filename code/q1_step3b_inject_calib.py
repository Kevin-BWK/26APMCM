# -*- coding: utf-8 -*-
"""第3步补充：在开发炉用**已保存的注入索引**标定 κ（只看开发炉，不碰确认炉）。

目的：当前 κ 是按"干预最少"选的，但检测没有真值；注入尖峰给出了可控真值，
可在开发炉上衡量不同 κ 的召回与误报，把 κ 的选择从"偏好"变成"数据"。

口径：
  * 注入位置与幅度读取 `injection_index.json`（seed=20261126），注入值 = 邻域中位 ×(1+δ)，δ 已存；
  * 未注入、非饱和点为误报分母；
  * 命中 = 该点被判为 suspect（检测层），另报"命中且升级为 confirmed"；
  * 每条指纹只统计一次，重复注入同一位置不重复计。

用法：python code/q1_step3b_inject_calib.py --run results/q1/<run_id>
"""
import argparse
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import q1_io  # noqa: E402
import q1_rules as R  # noqa: E402
from q1_step3_dev import DEV, detect_vector, promote_fast  # noqa: E402

PROJECT_ROOT = Path(__file__).resolve().parents[1]
KAPPAS = [4.0, 6.0, 8.0]
WINDOW = 11
SEED = "20261126"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", required=True, help="含 injection_index.json 的运行目录")
    ap.add_argument("--output", default=None)
    args = ap.parse_args()
    run_dir = (PROJECT_ROOT / args.run).resolve()
    out_dir = (PROJECT_ROOT / args.output).resolve() if args.output else run_dir
    out_dir.mkdir(parents=True, exist_ok=True)
    inj_all = json.loads((run_dir / "injection_index.json").read_text(encoding="utf-8"))
    cfg = R.load_config()

    rows = []
    for heat, fname in DEV.items():
        data = q1_io.read_heat(fname)
        values = data["values"].copy()
        sat = values == cfg["data"]["saturation_value"]
        valid0 = ~sat
        inj = np.array(inj_all[str(heat)][SEED], dtype=float)
        if inj.size == 0:
            continue
        med = np.array([np.median([values[int(i) - 1, int(j)], values[int(i) + 1, int(j)]])
                        for i, j, _ in inj])
        inj_val = np.maximum(med * (1.0 + inj[:, 2]), 0.0)
        for (i, j, _), v in zip(inj.astype(int), inj_val):
            values[i, j] = v
        # 注入位置在检测时视为有效观测（不人为暴露）
        for kappa in KAPPAS:
            suspect, no_judge = detect_vector(values, valid0, cfg, kappa, WINDOW)
            confirmed = promote_fast(suspect, valid0, max_run=2)
            hit = np.array([suspect[int(i), int(j)] for i, j, _ in inj])
            hits_conf = np.array([confirmed[int(i), int(j)] for i, j, _ in inj])
            fp = int(suspect.sum()) - int(hit.sum())
            rows.append({
                "heat": heat, "kappa": kappa, "n_injected": int(len(inj)),
                "recall_suspect": float(hit.mean()),
                "recall_confirmed": float(hits_conf.mean()),
                "suspect_total": int(suspect.sum()),
                "false_positions": fp,
                "fp_rate": fp / max(int(valid0.sum()) - len(inj), 1),
                "no_judge": int(no_judge.sum()),
            })
        print("附件%d 注入 %d 个，κ 扫描完成" % (heat, len(inj)))

    # 汇总（四炉等权）
    summary = []
    for kappa in KAPPAS:
        sub = [r for r in rows if r["kappa"] == kappa]
        summary.append({
            "kappa": kappa,
            "recall_suspect": float(np.mean([r["recall_suspect"] for r in sub])),
            "recall_confirmed": float(np.mean([r["recall_confirmed"] for r in sub])),
            "fp_rate": float(np.mean([r["fp_rate"] for r in sub])),
            "suspect_mean": float(np.mean([r["suspect_total"] for r in sub])),
        })
    print("\nκ 标定（四开发炉等权）：")
    for s in summary:
        print("  κ=%.0f: 召回(suspect)=%.3f 召回(confirmed)=%.3f 误报率=%.5f 疑似均值=%.0f"
              % (s["kappa"], s["recall_suspect"], s["recall_confirmed"], s["fp_rate"], s["suspect_mean"]))

    (out_dir / "step3b_kappa_calibration.json").write_text(
        json.dumps({"kappas": KAPPAS, "window": WINDOW, "seed": SEED,
                    "per_heat": rows, "summary": summary}, ensure_ascii=False, indent=2),
        encoding="utf-8")
    print("\n写出: %s" % (out_dir / "step3b_kappa_calibration.json"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
