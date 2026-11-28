# -*- coding: utf-8 -*-
"""Q2 第1步：规则边界验收（先写预期，再调用实现）。

C1  启动期低值零段 → 低值/启动期相容
C2  中段单点零（两侧高值）→ 突降掉数候选
C3  中段长零段 → 突降掉数候选，且不修复
C4  单点尖峰 → 疑似 → 确认 → 修复为两侧值
C5  两帧尖峰 → 确认并修复
C6  三帧尖峰 → 不确认（保留疑似）
C7  邻点不足 → 检测不可判
C8  常数列（MAD=0）→ 不误判
C9  氧耗全平 → s_U 取下限、端点零增量触发
C10 氧耗末段大跳变 → 端点触发（big_jump）
C11 零段缓冲 → 两侧各 5 s（10 帧）标不可用

用法：python code/q2_step1_boundary.py --output results/q2/<run_id>
"""
import argparse
import json
import sys
from datetime import datetime
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import q2_rules as R  # noqa: E402

PROJECT_ROOT = Path(__file__).resolve().parents[1]

EXPECTED = {
    "C1": {"desc": "启动期低值零段", "class": R.ZERO_CLASS["LOW"], "length": 95},
    "C2": {"desc": "中段单点零", "class": R.ZERO_CLASS["DROP"], "length": 1},
    "C3": {"desc": "中段长零段", "class": R.ZERO_CLASS["DROP"], "length": 10, "repaired": False},
    "C4": {"desc": "单点尖峰", "n_suspect": 1, "n_confirmed": 1, "n_repaired": 1, "repaired_value": 10.0},
    "C5": {"desc": "两帧尖峰", "n_suspect": 2, "n_confirmed": 2, "n_repaired": 2, "repaired_value": 10.0},
    "C6": {"desc": "三帧尖峰（两侧点复判为正常）", "n_suspect": 3, "n_confirmed": 0, "n_repaired": 0, "n_no_judge": 0},
    "C7": {"desc": "邻点不足", "no_judge": 3, "suspect": 0},
    "C8": {"desc": "常数列", "n_suspect": 0},
    "C9": {"desc": "氧耗全平", "s_U": 0.001, "triggered": True, "tail_zero_run": True},
    "C10": {"desc": "末段大跳变", "triggered": True, "big_jump": True},
    "C11": {"desc": "零段缓冲", "unavailable": [10, 32]},
}


def zero_case(g, cfg):
    segs = R.classify_all_zero_segments(g, cfg)
    return segs


def run_detect_repair(g, valid, cfg):
    suspect, no_judge = R.detect_suspects(g, valid, cfg)
    confirmed = R.promote_suspects(suspect, valid, cfg)
    blocked = confirmed.copy()
    support = valid & ~suspect & ~confirmed
    filled, repaired, sup = R.repair_series(g, blocked, support, cfg)
    return suspect, no_judge, confirmed, filled, repaired, sup


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--output", required=True)
    args = ap.parse_args()
    cfg = R.load_config()
    out_dir = (PROJECT_ROOT / args.output).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    started = datetime.now().astimezone()

    results, all_pass = [], True
    n = cfg["detection"]["window_frames"]

    # C1 启动期低值零段
    g = np.concatenate([np.zeros(95), np.full(50, 0.05)])
    seg = zero_case(g, cfg)[0]
    ok = seg["class"] == EXPECTED["C1"]["class"] and seg["length"] == EXPECTED["C1"]["length"]
    results.append({"case": "C1", "desc": EXPECTED["C1"]["desc"], "got": seg, "pass": ok})

    # C2 中段单点零
    g = np.concatenate([np.full(5, 10.0), [0.0], np.full(5, 10.0)])
    seg = zero_case(g, cfg)[0]
    ok = seg["class"] == EXPECTED["C2"]["class"] and seg["length"] == 1
    results.append({"case": "C2", "desc": EXPECTED["C2"]["desc"], "got": seg, "pass": ok})

    # C3 中段长零段：分类正确且不修复
    g = np.concatenate([np.full(5, 10.0), np.zeros(10), np.full(5, 10.0)])
    seg = zero_case(g, cfg)[0]
    valid = np.ones_like(g, dtype=bool)
    _, _, _, _, repaired3, _ = run_detect_repair(g, valid, cfg)
    ok = (seg["class"] == EXPECTED["C3"]["class"] and not repaired3.any())
    results.append({"case": "C3", "desc": EXPECTED["C3"]["desc"],
                    "got": {"class": seg["class"], "repaired": int(repaired3.sum())}, "pass": ok})

    # C4/C5/C6 尖峰
    for cid, spikes in (("C4", 1), ("C5", 2), ("C6", 3)):
        # 21 点构造：真实序列 >=775 点，短数组剔除疑似后邻点会不足
        g = np.full(21, 10.0); g[9:9 + spikes] = 500.0
        valid = np.ones_like(g, dtype=bool)
        suspect, no_judge, confirmed, filled, repaired, _ = run_detect_repair(g, valid, cfg)
        got = {"n_suspect": int(suspect.sum()), "n_confirmed": int(confirmed.sum()),
               "n_repaired": int(repaired.sum()), "n_no_judge": int(no_judge.sum())}
        exp = EXPECTED[cid]
        ok = (got["n_suspect"] == exp["n_suspect"] and got["n_confirmed"] == exp["n_confirmed"]
              and got["n_repaired"] == exp["n_repaired"]
              and got["n_no_judge"] == exp.get("n_no_judge", 0))
        if cid == "C6":
            ok = ok and list(np.where(suspect)[0]) == [9, 10, 11]
        if "repaired_value" in exp:
            ok = ok and R.close(float(filled[repaired][0]), exp["repaired_value"], cfg)
            got["repaired_value"] = float(filled[repaired][0])
        results.append({"case": cid, "desc": exp["desc"], "got": got, "pass": bool(ok)})

    # C7 邻点不足
    g = np.full(7, 10.0)
    valid = np.array([True, False, False, True, False, False, True])
    suspect, no_judge = R.detect_suspects(g, valid, cfg)
    ok = int(no_judge.sum()) == 3 and int(suspect.sum()) == 0
    results.append({"case": "C7", "desc": EXPECTED["C7"]["desc"],
                    "got": {"no_judge": int(no_judge.sum()), "suspect": int(suspect.sum())}, "pass": ok})

    # C8 常数列
    g = np.full(11, 5.0)
    valid = np.ones_like(g, dtype=bool)
    suspect, _ = R.detect_suspects(g, valid, cfg)
    results.append({"case": "C8", "desc": EXPECTED["C8"]["desc"],
                    "got": {"n_suspect": int(suspect.sum())}, "pass": int(suspect.sum()) == 0})

    # C9 氧耗全平
    Y = np.full(10, 2.0)
    trig = R.endpoint_trigger(Y, cfg["data"]["dt"], cfg)
    ok = R.close(trig["s_U"], 0.001, cfg) and trig["triggered"] and trig["tail_zero_run"]
    results.append({"case": "C9", "desc": EXPECTED["C9"]["desc"],
                    "got": {"s_U": trig["s_U"], "triggered": trig["triggered"],
                            "tail_zero_run": trig["tail_zero_run"]}, "pass": bool(ok)})

    # C10 末段大跳变
    Y = np.concatenate([np.arange(0, 80, 10.0), [1000.0]])
    trig = R.endpoint_trigger(Y, cfg["data"]["dt"], cfg)
    ok = trig["triggered"] and trig["big_jump"]
    results.append({"case": "C10", "desc": EXPECTED["C10"]["desc"],
                    "got": {"triggered": trig["triggered"], "big_jump": trig["big_jump"],
                            "last_jump": trig["last_jump"], "s_U": trig["s_U"]}, "pass": bool(ok)})

    # C11 零段缓冲
    g = np.concatenate([np.full(20, 5.0), np.zeros(3), np.full(20, 5.0)])
    zeros = R.zero_segments(g)
    buffer = int(cfg["delay"]["zero_buffer_s"] / cfg["data"]["dt"])
    mask = np.ones_like(g, dtype=bool)
    for s, e in zeros:
        mask[max(0, s - buffer):min(len(g), e + 1 + buffer)] = False
    idx = np.where(~mask)[0]
    ok = [int(idx[0]), int(idx[-1])] == EXPECTED["C11"]["unavailable"]
    results.append({"case": "C11", "desc": EXPECTED["C11"]["desc"],
                    "got": {"unavailable": [int(idx[0]), int(idx[-1])]}, "pass": bool(ok)})

    for r in results:
        all_pass &= bool(r["pass"])
        print("[%s] %-4s %-16s %s" % ("PASS" if r["pass"] else "FAIL", r["case"], r["desc"],
                                      "" if r["pass"] else json.dumps(r["got"], ensure_ascii=False, default=str)))

    summary = {"step": 1, "config_version": cfg["config_version"],
               "started": started.isoformat(timespec="seconds"),
               "ended": datetime.now().astimezone().isoformat(timespec="seconds"),
               "cases": results, "all_pass": bool(all_pass)}
    (out_dir / "step1_boundary_check.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    print("\n第1步:", "PASS" if all_pass else "FAIL", "->", out_dir)
    return 0 if all_pass else 1


if __name__ == "__main__":
    sys.exit(main())
