# -*- coding: utf-8 -*-
"""问题一 · 第1步：固定状态、支撑与评价定义，并用边界案例验收。

纪律：**先写预期值/预期状态（EXPECTED），再调用实现**。任何一条与预期不符即失败，
失败的案例保留在输出里，不修改实现去迎合预期（改规则要改配置并记录）。

案例清单（对应验收清单第1步）：
  C1 全饱和            C2 无支撑（孤立有效点被饱和包围）   C3 仅单点（无面积单元）
  C4 合法两点段         C5 缺失端点（不外推）             C6 短普通缺段（1帧，可修）
  C7 超长缺段（3帧，不修） C8 夹饱和的短缺段（不可跨越）     C9 MAD为零（阈值不退化）

用法：python code/q1_step1_boundary.py --output results/q1/<run_id>
"""
import argparse
import json
import sys
from datetime import datetime
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import q1_rules as R  # noqa: E402

PROJECT_ROOT = Path(__file__).resolve().parents[1]

# =====================================================================
# 预期结果（先写死；实现通过与否以此为准）
# =====================================================================
EXPECTED = {
    "C1": {"desc": "全饱和 4×5",
           "sat_count": 20, "status_all_saturated": True,
           "n_repaired": 0, "n_confirmed": 0},
    "C2": {"desc": "孤立有效点被饱和包围：邻域不足，不得判定、不得修复",
           "n_suspect": 0, "n_repaired": 0,
           "status_of_valid_point": R.VALID},
    "C3": {"desc": "整列仅一个有效点：可返回观测值，但不能生成面积单元",
           "segments": [{"len": 1, "linear_only": False, "can_area": False}]},
    "C4": {"desc": "合法两点段：允许线性，不得声称有曲率",
           "segments": [{"len": 2, "linear_only": True, "can_area": False}]},
    "C5": {"desc": "首帧为缺测：缺失端点不外推，判不可恢复",
           "n_repaired": 0, "status_at_gap": R.UNRECOVERABLE},
    "C6": {"desc": "中间 1 帧缺测、两侧有效：线性修复，值=两侧均值，记录支撑",
           "n_repaired": 1, "repaired_value": 30.0,
           "support": [(1, 0), (3, 0)], "status_at_gap": R.REPAIRED},
    "C7": {"desc": "连续 3 帧缺测：超过跨度上限 2，不修复",
           "n_repaired": 0, "status_at_gap": R.UNRECOVERABLE},
    "C8": {"desc": "1 帧缺测但左邻为饱和：饱和为屏障，不得跨越修复",
           "n_repaired": 0, "status_at_gap": R.UNRECOVERABLE},
    "C9": {"desc": "常数列（MAD=0）中注入单点尖峰：阈值不得退化为 0，应标 1 个疑似并升级为确认坏",
           "n_suspect": 1, "suspect_at": (3, 0), "n_confirmed": 1,
           "confirmed_at": (3, 0), "n_repaired": 1, "repaired_value_is_interp": True},
}

SAT = 65535


def make_case_C1(cfg):
    stack = np.full((4, 5), SAT, dtype=float)
    valid = np.zeros_like(stack, dtype=bool)
    sat = R.saturation_mask(stack, SAT)
    return stack, valid, sat, None


def make_case_C2(cfg):
    stack = np.full((5, 1), SAT, dtype=float)
    stack[2, 0] = 100.0
    valid = np.zeros_like(stack, dtype=bool)
    valid[2, 0] = True
    sat = R.saturation_mask(stack, SAT)
    return stack, valid, sat, None


def make_case_C3(cfg):
    row = np.full(6, SAT, dtype=float)
    row[2] = 120.0
    stack = row.reshape(1, -1)
    valid = ~R.saturation_mask(stack, SAT)
    return stack, valid, R.saturation_mask(stack, SAT), None


def make_case_C4(cfg):
    row = np.full(6, SAT, dtype=float)
    row[2:4] = [120.0, 130.0]
    stack = row.reshape(1, -1)
    valid = ~R.saturation_mask(stack, SAT)
    return stack, valid, R.saturation_mask(stack, SAT), None


def make_case_C5(cfg):
    stack = np.array([10.0, 20.0, 30.0, 40.0]).reshape(-1, 1)
    valid = np.ones_like(stack, dtype=bool)
    blocked = np.zeros_like(valid)
    blocked[0, 0] = True          # 首帧缺测
    valid[0, 0] = False
    return stack, valid, np.zeros_like(valid), blocked


def make_case_C6(cfg):
    stack = np.array([10.0, 20.0, 30.0, 40.0]).reshape(-1, 1)
    valid = np.ones_like(stack, dtype=bool)
    blocked = np.zeros_like(valid)
    blocked[2, 0] = True          # 中间缺测，两侧 20 / 40 → 30
    valid[2, 0] = False
    return stack, valid, np.zeros_like(valid), blocked


def make_case_C7(cfg):
    stack = np.array([10.0, 20.0, 30.0, 40.0, 50.0, 60.0]).reshape(-1, 1)
    valid = np.ones_like(stack, dtype=bool)
    blocked = np.zeros_like(valid)
    blocked[1:4, 0] = True        # 连续 3 帧
    valid[1:4, 0] = False
    return stack, valid, np.zeros_like(valid), blocked


def make_case_C8(cfg):
    stack = np.array([10.0, SAT, 0.0, 40.0]).reshape(-1, 1)
    valid = ~R.saturation_mask(stack, SAT)
    blocked = np.zeros_like(valid)
    blocked[2, 0] = True          # 缺测，左邻为饱和
    valid[2, 0] = False
    return stack, valid, R.saturation_mask(stack, SAT), blocked


def make_case_C9(cfg):
    col = np.full((6, 1), 100.0)
    col[3, 0] = 500.0             # 单点尖峰
    stack = col
    valid = np.ones_like(stack, dtype=bool)
    return stack, valid, np.zeros_like(valid), None


MAKERS = {"C1": make_case_C1, "C2": make_case_C2, "C3": make_case_C3, "C4": make_case_C4,
          "C5": make_case_C5, "C6": make_case_C6, "C7": make_case_C7, "C8": make_case_C8,
          "C9": make_case_C9}


def run_case(cid, cfg):
    stack, valid, sat, blocked = MAKERS[cid](cfg)
    obs_valid = valid & ~sat
    suspects = R.detect_suspects(stack, obs_valid, cfg)
    confirmed = R.promote_suspects(suspects, obs_valid, cfg)
    blocked_eff = (blocked if blocked is not None else np.zeros_like(obs_valid)) | confirmed
    support_valid = obs_valid & ~suspects & ~confirmed
    plan = R.repair_plan(stack, blocked_eff, support_valid, cfg)
    status = R.assemble_status(blocked_eff, suspects, confirmed, plan, sat)
    res = {"suspects": suspects, "confirmed": confirmed, "plan": plan, "status": status,
           "stack": stack, "valid": obs_valid, "sat": sat, "blocked": blocked_eff}
    return res


def check(cid, res, cfg):
    exp = EXPECTED[cid]
    got, fails = {}, []
    if "sat_count" in exp:
        got["sat_count"] = int(res["sat"].sum())
    if exp.get("status_all_saturated"):
        got["status_all_saturated"] = bool((res["status"] == R.SATURATED).all())
    if "n_suspect" in exp:
        got["n_suspect"] = int(res["suspects"].sum())
    if "suspect_at" in exp:
        got["suspect_at"] = tuple(int(x) for x in np.argwhere(res["suspects"])[0]) if res["suspects"].any() else None
    if "n_confirmed" in exp:
        got["n_confirmed"] = int(res["confirmed"].sum())
    if "confirmed_at" in exp:
        got["confirmed_at"] = tuple(int(x) for x in np.argwhere(res["confirmed"])[0]) if res["confirmed"].any() else None
    if "n_repaired" in exp:
        got["n_repaired"] = len(res["plan"])
    if "repaired_value" in exp:
        got["repaired_value"] = (list(res["plan"].values())[0]["value"] if res["plan"] else None)
    if "support" in exp:
        got["support"] = (list(res["plan"].values())[0]["support"] if res["plan"] else None)
    if "status_of_valid_point" in exp:
        idx = tuple(int(x) for x in np.argwhere(res["valid"])[0])
        got["status_of_valid_point"] = str(res["status"][idx])
    if "status_at_gap" in exp:
        idx = tuple(int(x) for x in np.argwhere(res["blocked"])[0])
        got["status_at_gap"] = str(res["status"][idx])
    if "segments" in exp:
        got["segments"] = R.segment_lengths(res["valid"][0, :])
    if "repaired_value_is_interp" in exp:
        got["repaired_value_is_interp"] = bool(res["plan"] and len(res["plan"]) == 1)

    # 数值/状态比较（浮点用工程容限）
    for k, want in exp.items():
        if k in ("desc",):
            continue
        have = got.get(k)
        if k in ("repaired_value",) and isinstance(want, float) and isinstance(have, float):
            ok = R.close(have, want, cfg)
        else:
            ok = (have == want)
        if not ok:
            fails.append({"field": k, "expected": want, "got": have})
    return {"case": cid, "desc": exp["desc"], "got": got,
            "status": str(res["status"][0, 0]), "pass": not fails, "mismatches": fails}


def main() -> int:
    ap = argparse.ArgumentParser(description="Q1 第1步：规则定义与边界案例验收")
    ap.add_argument("--output", required=True)
    ap.add_argument("--config", default=None)
    args = ap.parse_args()
    cfg_path = Path(args.config) if args.config else (PROJECT_ROOT / "code" / "q1_config.json")
    cfg = R.load_config(cfg_path)

    out_dir = (PROJECT_ROOT / args.output).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    started = datetime.now().astimezone()

    results, all_pass = [], True
    for cid in EXPECTED:
        res = run_case(cid, cfg)
        chk = check(cid, res, cfg)
        results.append(chk)
        all_pass &= chk["pass"]
        print("[%s] %-46s → %s" % ("PASS" if chk["pass"] else "FAIL", cid + " " + chk["desc"],
                                   "通过" if chk["pass"] else chk["mismatches"]))

    ended = datetime.now().astimezone()
    summary = {
        "step": 1,
        "config": str(cfg_path),
        "config_version": cfg["config_version"],
        "started": started.isoformat(timespec="seconds"),
        "ended": ended.isoformat(timespec="seconds"),
        "cases": results,
        "all_pass": bool(all_pass),
        "note": "预期值在实现之前写入脚本（EXPECTED），失败案例不改预期",
    }
    (out_dir / "step1_boundary_check.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    print("\n第1步验收: %s" % ("PASS" if all_pass else "FAIL"))
    print("输出: %s" % (out_dir / "step1_boundary_check.json"))
    return 0 if all_pass else 1


if __name__ == "__main__":
    sys.exit(main())
