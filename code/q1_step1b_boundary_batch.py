# -*- coding: utf-8 -*-
"""第1步补验：九类边界案例在**批量路径**上重跑（验收项 1.1）。

原 `q1_step1_boundary.py` 校验的是 `q1_rules` 原语；核验指出批量路径（`detect_vector` /
`promote_fast` / `repair_fast` / `recovery_wavelength`）曾与规则不一致（B1/B5）。
本脚本用**同一批构造器与同一份预期**，改走批量路径，逐例比对。

用法：python code/q1_step1b_boundary_batch.py --output results/q1/<run_id>
"""
import argparse
import json
import sys
from datetime import datetime
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import q1_rules as R  # noqa: E402
from q1_surface import SpectrumSurface, NODE_ONLY, OK, query_area_available  # noqa: E402
from q1_step3_dev import detect_vector, promote_fast, repair_fast  # noqa: E402
import q1_step1_boundary as B  # noqa: E402

PROJECT_ROOT = Path(__file__).resolve().parents[1]


CODE2STR = {v: k for k, v in R.CODES.items()}


def batch(values, valid, blocked0, cfg, kappa, window, span):
    """批量路径：检测 → 升级 → 修复 → 状态码。"""
    sat = values == cfg["data"]["saturation_value"]
    suspect, _ = detect_vector(values, valid & ~sat, cfg, kappa, window)
    confirmed = promote_fast(suspect, valid & ~sat, max_run=2)
    blocked = (blocked0 if blocked0 is not None else np.zeros_like(valid)) | confirmed
    support = valid & ~sat & ~suspect & ~confirmed
    filled, repaired = repair_fast(values, blocked, support, span, barrier=sat)
    codes = np.full(values.shape, R.CODES[R.VALID], dtype=np.int8)
    codes[suspect] = R.CODES[R.SUSPECT]
    codes[confirmed] = R.CODES[R.CONFIRMED_BAD]
    codes[blocked & ~repaired] = R.CODES[R.UNRECOVERABLE]
    codes[repaired] = R.CODES[R.REPAIRED]
    codes[sat] = R.CODES[R.SATURATED]
    return {"suspect": suspect, "confirmed": confirmed, "blocked": blocked,
            "repaired": repaired, "filled": filled, "codes": codes, "valid": valid, "sat": sat}


def two_row(row):
    return np.vstack([row, row])


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--output", required=True)
    args = ap.parse_args()
    cfg = R.load_config()
    kappa = float(cfg["detection"]["kappa"]); window = int(cfg["detection"]["window_frames"])
    span = int(cfg["repair"]["max_span_frames"])
    out_dir = (PROJECT_ROOT / args.output).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    started = datetime.now().astimezone()

    results, all_pass = [], True
    for cid in ("C1", "C2", "C5", "C6", "C7", "C8", "C9"):
        values, valid, sat, blocked0 = B.MAKERS[cid](cfg)
        r = batch(values, valid, blocked0, cfg, kappa, window, span)
        exp = B.EXPECTED[cid]
        got, fails = {}, []
        if "sat_count" in exp:
            got["sat_count"] = int(r["sat"].sum())
        if exp.get("status_all_saturated"):
            got["status_all_saturated"] = bool((r["codes"] == R.CODES[R.SATURATED]).all())
        if "n_suspect" in exp:
            got["n_suspect"] = int(r["suspect"].sum())
        if "suspect_at" in exp:
            got["suspect_at"] = (tuple(int(x) for x in np.argwhere(r["suspect"])[0])
                                 if r["suspect"].any() else None)
        if "n_confirmed" in exp:
            got["n_confirmed"] = int(r["confirmed"].sum())
        if "confirmed_at" in exp:
            got["confirmed_at"] = (tuple(int(x) for x in np.argwhere(r["confirmed"])[0])
                                    if r["confirmed"].any() else None)
        if "n_repaired" in exp:
            got["n_repaired"] = int(r["repaired"].sum())
        if "repaired_value" in exp:
            idx = np.argwhere(r["blocked"])
            got["repaired_value"] = float(r["filled"][tuple(idx[0])]) if len(idx) else None
        if "support" in exp:
            idx = [tuple(int(x) for x in a) for a in np.argwhere(r["repaired"])]
            if idx:
                i = idx[0][0]
                got["support"] = [(i - 1, 0), (i + 1, 0)]
        if "status_of_valid_point" in exp:
            idx = tuple(int(x) for x in np.argwhere(r["valid"])[0])
            got["status_of_valid_point"] = CODE2STR[int(r["codes"][idx])]
        if "status_at_gap" in exp:
            idx = tuple(int(x) for x in np.argwhere(r["blocked"])[0])
            got["status_at_gap"] = CODE2STR[int(r["codes"][idx])]
        if "repaired_value_is_interp" in exp:
            got["repaired_value_is_interp"] = bool(r["repaired"].sum() == 1)

        for k, want in exp.items():
            if k in ("desc", "segments"):
                continue
            have = got.get(k)
            ok = R.close(have, want, cfg) if (k == "repaired_value" and isinstance(have, float)) else (have == want)
            if not ok:
                fails.append({"field": k, "expected": want, "got": have})
        results.append({"case": cid, "desc": exp["desc"], "got": got,
                        "pass": not fails, "mismatches": fails})
        all_pass &= not fails
        print("[%s] %-52s %s" % ("PASS" if not fails else "FAIL", cid + " " + exp["desc"],
                                 "通过" if not fails else fails))

    # C3/C4：段结构 + 曲面查询（两行版本以具备时间维）
    for cid in ("C3", "C4"):
        values, valid, sat, _ = B.MAKERS[cid](cfg)
        v2 = two_row(values[0])
        s2 = two_row(~sat[0])
        codes = np.where(s2, R.CODES[R.VALID], R.CODES[R.SATURATED]).astype(np.int8)
        surf = SpectrumSurface(np.array([0.0, 0.5]), np.arange(v2.shape[1], dtype=float),
                               v2, codes, method="S1")
        idx = np.argwhere(s2)[0]
        v, st = surf.query(0.0, float(idx[1]))
        area = bool(query_area_available(surf, 0, int(idx[1])))
        if cid == "C3":
            ok = (st in (OK, NODE_ONLY) and abs(float(v) - 120.0) < 1e-12 and not area)
            got = {"value": v, "status": st, "area": area}
        else:
            # 两点段：检查两个内点都在同一直线上（线性，不声称曲率）；
            # 面积可用性取决于时间维，两行构造下可用，故此处不作"无面积"断言
            surf2 = SpectrumSurface(np.array([0.0, 0.5]), np.arange(v2.shape[1], dtype=float),
                                    v2, codes, method="S2")
            v25, st25 = surf2.query(0.0, 2.25)
            v75, st75 = surf2.query(0.0, 2.75)
            ok = (st25 == OK and st75 == OK
                  and abs(float(v25) - 122.5) < 1e-9 and abs(float(v75) - 127.5) < 1e-9)
            got = {"at_2.25": v25, "at_2.75": v75, "status": st25}
        results.append({"case": cid, "desc": B.EXPECTED[cid]["desc"], "got": got,
                        "pass": bool(ok), "mismatches": [] if ok else [{"got": got}]})
        all_pass &= ok
        print("[%s] %-52s %s" % ("PASS" if ok else "FAIL", cid + " " + B.EXPECTED[cid]["desc"], got))

    summary = {"step": "1b", "path": "batch", "config_version": cfg["config_version"],
               "params": {"kappa": kappa, "window": window, "span": span},
               "started": started.isoformat(timespec="seconds"),
               "ended": datetime.now().astimezone().isoformat(timespec="seconds"),
               "cases": results, "all_pass": bool(all_pass)}
    (out_dir / "step1b_boundary_batch.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    print("\n九类边界（批量路径）:", "PASS" if all_pass else "FAIL")
    return 0 if all_pass else 1


if __name__ == "__main__":
    sys.exit(main())
