# -*- coding: utf-8 -*-
"""问题一 · 第2步：S1/S2 最小正确实现与硬性检查。

检查项（对应验收清单第2步）：
  A S1 在非等距网格上对常数面/平面/双线性函数精确求值（对照解析式，非调用自身）
  B S1 相邻有效单元公共边连续
  C S2 通过有效结点
  D S2 两点段按线性处理
  E S2 非负单调段不外溢（数学范围 + 预设容限）
  F S2 相邻时间片在共帧处一致
  G 饱和/长缺段/域外返回不可用；孤立结点可查值但不生成面积单元
  H 保存 → 重载：固定查询集数值与状态一致
  I 独立手算：单个单元双线性值由显式算术得出，与实现比对
  J 开发炉局部演示：热1裁剪 → 检测/修复 → S1/S2 曲面、审计表样例、图、可重载模型

用法：python code/q1_step2_checks.py --output results/q1/<run_id>
"""
import argparse
import json
import sys
from datetime import datetime
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import q1_io  # noqa: E402
import q1_rules as R  # noqa: E402
from q1_surface import SpectrumSurface, OK, OUTSIDE, NO_CELL, ISOLATED, query_area_available  # noqa: E402

PROJECT_ROOT = Path(__file__).resolve().parents[1]

# 非等距测试网格
TIMES = np.array([0.0, 0.5, 1.0, 2.0, 3.0])
WAV = np.array([340.0, 340.5, 341.2, 342.9, 345.0])


def surface_from(values, method="S1", blocked=None, sat=None):
    n_t, n_w = values.shape
    status = np.full((n_t, n_w), R.CODES[R.VALID], dtype=np.int8)
    if sat is not None:
        status[sat] = R.CODES[R.SATURATED]
    if blocked is not None:
        status[blocked] = R.CODES[R.UNRECOVERABLE]
    return SpectrumSurface(TIMES[:n_t], WAV[:n_w], values, status, method=method)


def check_A(cfg):
    """S1 对常数/平面/双线性解析式精确求值。"""
    out = []
    T, W = np.meshgrid(TIMES, WAV, indexing="ij")
    cases = {
        "constant": (np.full(T.shape, 7.0), lambda t, w: 7.0),
        "plane": (2.0 * T + 3.0 * W, lambda t, w: 2.0 * t + 3.0 * w),
        "bilinear": (1.0 + 0.5 * T - 0.2 * W + 0.03 * T * W,
                     lambda t, w: 1.0 + 0.5 * t - 0.2 * w + 0.03 * t * w),
    }
    rng = np.random.default_rng(20261126)
    for name, (vals, f) in cases.items():
        surf = surface_from(vals, "S1")
        errs = []
        for _ in range(300):
            t = rng.uniform(TIMES[0], TIMES[-1])
            w = rng.uniform(WAV[0], WAV[-1])
            v, st = surf.query(t, w)
            if st != OK:
                errs.append(np.inf)
            else:
                errs.append(abs(v - f(t, w)))
        out.append({"case": "A:" + name, "max_abs_err": float(np.max(errs)),
                    "pass": bool(max(errs) <= 1e-8 + 1e-10 * abs(f(1, 341)))})
    return out


def check_B(cfg):
    """相邻有效单元在公共边无跳变：边上取值 = 共享两角点的线性插值（解析式）。

    说明：首版用 ±1e-9 两侧探针比较，差值 ~2×斜率×1e-9 会超过 1e-8 容限，
    那是探针设计缺陷；现改为在公共边上直接对比共享角点解析值。
    """
    rng = np.random.default_rng(7)
    vals = rng.uniform(0, 100, size=(len(TIMES), len(WAV)))
    surf = surface_from(vals, "S1")
    errs = []
    for j in (0, 1, 2):                      # 公共边在 wav[j+1]
        for t in np.linspace(TIMES[0], TIMES[-1], 7):
            i = int(np.searchsorted(TIMES, t, side="right") - 1)
            i = min(max(i, 0), len(TIMES) - 2)
            a = (t - TIMES[i]) / (TIMES[i + 1] - TIMES[i])
            shared = (1 - a) * vals[i, j + 1] + a * vals[i + 1, j + 1]
            v, st = surf.query(t, WAV[j + 1])
            errs.append(np.inf if st != OK else abs(v - shared))
    return [{"case": "B:shared_edge_no_jump", "max_abs_diff": float(np.max(errs)),
             "pass": bool(np.max(errs) <= 1e-8 + 1e-10 * 100)}]


def check_C(cfg):
    """S2 通过有效结点。"""
    rng = np.random.default_rng(11)
    vals = rng.uniform(0, 100, size=(len(TIMES), len(WAV)))
    surf = surface_from(vals, "S2")
    errs = []
    for i in range(len(TIMES)):
        for j in range(len(WAV)):
            v, st = surf.query(TIMES[i], WAV[j])
            if st != OK:
                errs.append(np.inf)
            else:
                errs.append(abs(v - vals[i, j]))
    return [{"case": "C:S2_knots", "max_abs_err": float(np.max(errs)),
             "pass": bool(np.max(errs) <= 1e-8 + 1e-10 * 100)}]


def check_D(cfg):
    """两点段：整帧只有两个有效结点 → 线性。"""
    vals = np.full((len(TIMES), len(WAV)), np.nan)
    block = np.ones_like(vals, dtype=bool)
    vals[:, 1:3] = 10.0
    block[:, 1:3] = False
    vals[0, 1], vals[0, 2] = 20.0, 40.0
    surf = surface_from(vals, "S2", blocked=block)
    mid = 0.5 * (WAV[1] + WAV[2])
    v, st = surf.query(TIMES[0], mid)
    expect = 30.0
    return [{"case": "D:S2_two_point_linear", "value": v, "status": st,
             "expected": expect, "pass": bool(st == OK and R.close(v, expect, cfg))}]


def check_E(cfg):
    """非负单调段不外溢。"""
    seg = np.array([0.0, 5.0, 6.0])       # 单调非负
    vals = np.full((2, len(seg)), np.nan)
    block = np.ones_like(vals, dtype=bool)
    vals[:, :] = seg[None, :]
    block[:, :] = False
    surf = surface_from(vals, "S2", blocked=block)
    lo, hi = float(seg.min()), float(seg.max())
    vals_q = []
    for k in range(51):
        w = seg.size and (WAV[0] + (WAV[2] - WAV[0]) * k / 50)
        v, st = surf.query(TIMES[0], w)
        if st == OK:
            vals_q.append(v)
    inside = all(lo - 1e-9 <= v <= hi + 1e-9 for v in vals_q)
    return [{"case": "E:S2_no_overshoot", "min": float(min(vals_q)), "max": float(max(vals_q)),
             "range": [lo, hi], "pass": bool(inside)}]


def check_F(cfg):
    """相邻时间片在共帧处一致：t_i 处取值 = 第 i 帧 PCHIP 的解析值（含非结点波长）。

    说明：与 B 同理，首版 ±1e-9 探针的差值被斜率放大；改为与独立计算的帧内 PCHIP 比对。
    """
    from scipy.interpolate import PchipInterpolator
    rng = np.random.default_rng(13)
    vals = rng.uniform(0, 100, size=(len(TIMES), len(WAV)))
    surf = surface_from(vals, "S2")
    errs = []
    for i in range(1, len(TIMES)):
        p = PchipInterpolator(WAV, vals[i])
        for w in np.linspace(WAV[0], WAV[-1], 11):
            v, st = surf.query(TIMES[i], w)
            errs.append(np.inf if st != OK else abs(v - float(p(w))))
    return [{"case": "F:S2_time_slab_consistency", "max_abs_diff": float(np.max(errs)),
             "pass": bool(np.max(errs) <= 1e-8 + 1e-10 * 100)}]


def check_G(cfg):
    """饱和/长缺段/域外/孤立结点。"""
    out = []
    vals = np.arange(20.0).reshape(4, 5)
    sat = np.zeros_like(vals, dtype=bool)
    sat[1, 2] = True
    surf = surface_from(vals, "S1", sat=sat)
    v, st = surf.query(0.6, WAV[2] + 1e-6)      # 落在含饱和角的单元
    out.append({"case": "G:saturated_cell_S1", "status": st, "value": v,
                "pass": bool(st == NO_CELL and v is None)})
    v, st = surf.query(-0.1, WAV[0])            # 时间外推
    out.append({"case": "G:outside_time", "status": st, "pass": st == OUTSIDE})
    v, st = surf.query(0.1, WAV[-1] + 1.0)      # 波长外推
    out.append({"case": "G:outside_wav", "status": st, "pass": st == OUTSIDE})

    # 孤立结点（S2）：整帧只有一个有效点
    vals2 = np.full((3, 5), np.nan)
    block2 = np.ones_like(vals2, dtype=bool)
    vals2[:, 2] = 50.0
    block2[:, 2] = False
    surf2 = surface_from(vals2, "S2", blocked=block2)
    v, st = surf2.query(TIMES[0], WAV[2])
    out.append({"case": "G:isolated_node_value", "value": v, "status": st,
                "pass": bool(st == OK and R.close(v, 50.0, cfg))})
    v, st = surf2.query(TIMES[0], WAV[2] + 0.1)
    out.append({"case": "G:isolated_node_offnode", "status": st,
                "pass": st in (ISOLATED, NO_CELL)})
    out.append({"case": "G:isolated_node_no_area", "area": bool(query_area_available(surf2, 0, 1)),
                "pass": not query_area_available(surf2, 0, 1)})
    return out


def check_H(cfg, tmp_dir):
    """保存 → 重载一致。"""
    rng = np.random.default_rng(17)
    vals = rng.uniform(0, 100, size=(len(TIMES), len(WAV)))
    surf = surface_from(vals, "S2")
    path = tmp_dir / "model_roundtrip.npz"
    surf.save(path)
    back = SpectrumSurface.load(path)
    rng2 = np.random.default_rng(18)
    bad = 0
    for _ in range(200):
        t = rng2.uniform(TIMES[0], TIMES[-1])
        w = rng2.uniform(WAV[0], WAV[-1])
        v1, s1 = surf.query(t, w)
        v2, s2 = back.query(t, w)
        if s1 != s2:
            bad += 1
        elif s1 == OK and not R.close(v1, v2, cfg):
            bad += 1
    return [{"case": "H:save_reload", "mismatches": int(bad), "pass": bad == 0,
             "path": str(path)}]


def check_I(cfg):
    """独立手算：单元 (i=0,j=0) 在 a=0.25,b=0.75 处的双线性值。"""
    corners = {(0, 0): 10.0, (1, 0): 20.0, (0, 1): 30.0, (1, 1): 40.0}
    vals = np.full((len(TIMES), len(WAV)), np.nan)
    for (i, j), v in corners.items():
        vals[i, j] = v
    vals[1:, 2:] = 0.0
    surf = surface_from(vals, "S1")
    a, b = 0.25, 0.75
    t = TIMES[0] + a * (TIMES[1] - TIMES[0])
    w = WAV[0] + b * (WAV[1] - WAV[0])
    hand = ((1 - a) * (1 - b) * 10.0 + a * (1 - b) * 20.0
            + (1 - a) * b * 30.0 + a * b * 40.0)
    v, st = surf.query(t, w)
    return [{"case": "I:hand_bilinear", "hand": hand, "impl": v, "status": st,
             "pass": bool(st == OK and R.close(hand, v, cfg))}]


def demo(cfg, out_dir, run_meta):
    """开发炉（附件1）局部演示：检测/修复 → S1/S2 → 审计样例/图/保存重载。"""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    data = q1_io.read_heat("Attachment 1. Heat No. 6B03205.xlsb")
    i0, i1, j0, j1 = 300, 360, 600, 800
    c = q1_io.crop(data, i0, i1, j0, j1)
    values = c["values"]
    codes = q1_io.initial_status(values, cfg)

    sat = codes == R.CODES[R.SATURATED]
    obs_valid = ~sat
    suspects = R.detect_suspects(values, obs_valid, cfg)
    confirmed = R.promote_suspects(suspects, obs_valid, cfg)
    blocked = confirmed.copy()
    support_valid = obs_valid & ~suspects & ~confirmed
    plan = R.repair_plan(values, blocked, support_valid, cfg)
    status_str = R.assemble_status(blocked, suspects, confirmed, plan, sat)
    status_codes = q1_io.status_to_codes(status_str)
    filled = q1_io.fill_repairs(values, status_str, plan)

    s1 = SpectrumSurface(c["times"], c["wav"], filled, status_codes, method="S1")
    s2 = SpectrumSurface(c["times"], c["wav"], filled, status_codes, method="S2")

    # 采样网格（用于绘图与后续数值核对）
    tg = np.linspace(c["times"][0], c["times"][-1], 40)
    wg = np.linspace(c["wav"][0], c["wav"][-1], 60)
    grid = {}
    for name, surf in (("S1", s1), ("S2", s2)):
        Z, ok = [], []
        for t in tg:
            row, row_ok = [], []
            for w in wg:
                v, st = surf.query(t, w)
                row.append(np.nan if v is None else v)
                row_ok.append(1 if st == OK else 0)
            Z.append(row); ok.append(row_ok)
        grid[name] = np.array(Z)

    # 图
    fig, axes = plt.subplots(1, 2, figsize=(10.5, 3.8), sharey=True)
    for ax, name in zip(axes, ("S1", "S2")):
        im = ax.imshow(grid[name], aspect="auto", origin="lower", cmap="viridis",
                       extent=[wg[0], wg[-1], tg[0], tg[-1]])
        ax.set_title("%s crop (heat1, frames %d-%d)" % (name, i0, i1 - 1))
        ax.set_xlabel("wavelength (nm)")
        fig.colorbar(im, ax=ax, label="intensity")
    axes[0].set_ylabel("time (s)")
    fig.savefig(out_dir / "step2_demo_surfaces.png", dpi=130, bbox_inches="tight")
    plt.close(fig)

    # 审计样例（被修复点）
    audit_rows = ["heat,attachment,status,time_s,wav_nm,original,replacement,method,support,offline_online"]
    for (i, j), item in list(plan.items())[:50]:
        audit_rows.append("6B03205,%d,%s,%.2f,%.3f,%.6f,%.6f,%s,%s,%s" % (
            1, R.REPAIRED, c["times"][i], c["wav"][j], values[i, j], item["value"],
            "linear_time", item["support"], "offline"))
    for _i, _j in list(zip(*np.where(suspects)))[:20]:
        audit_rows.append("6B03205,%d,%s,%.2f,%.3f,%.6f,,%s,%s,%s" % (
            1, R.SUSPECT, c["times"][_i], c["wav"][_j], values[_i, _j], "none", "[]", "offline"))
    (out_dir / "step2_audit_sample.csv").write_text("\ufeff" + "\n".join(audit_rows) + "\n", encoding="utf-8")

    # 保存 + 重载 + 采样
    model_path = out_dir / "step2_demo_model_S1.npz"
    s1.save(model_path)
    reloaded = SpectrumSurface.load(model_path)
    mism = 0
    for t in tg[::5]:
        for w in wg[::7]:
            v1, st1 = s1.query(t, w)
            v2, st2 = reloaded.query(t, w)
            if st1 != st2 or (st1 == OK and not R.close(v1, v2, cfg)):
                mism += 1
    np.savez_compressed(out_dir / "step2_demo_grids.npz", tg=tg, wg=wg, S1=grid["S1"], S2=grid["S2"])

    return {
        "crop": {"frames": [i0, i1], "wav_idx": [j0, j1], "shape": list(values.shape)},
        "counts": {"suspects": int(suspects.sum()), "confirmed": int(confirmed.sum()),
                   "repaired": len(plan), "saturated": int(sat.sum()),
                   "unrecoverable": int((status_str == R.UNRECOVERABLE).sum())},
        "s1_ok_fraction": float(np.mean(~np.isnan(grid["S1"]))),
        "s2_ok_fraction": float(np.mean(~np.isnan(grid["S2"]))),
        "reload_mismatches": int(mism),
        "artifacts": {
            "figure": str(out_dir / "step2_demo_surfaces.png"),
            "audit_sample": str(out_dir / "step2_audit_sample.csv"),
            "model_S1": str(model_path),
            "grids": str(out_dir / "step2_demo_grids.npz"),
        },
    }


def main() -> int:
    ap = argparse.ArgumentParser(description="Q1 第2步：S1/S2 最小实现与硬性检查")
    ap.add_argument("--output", required=True)
    ap.add_argument("--config", default=None)
    ap.add_argument("--skip-demo", action="store_true")
    args = ap.parse_args()
    cfg = R.load_config(args.config)
    out_dir = (PROJECT_ROOT / args.output).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    started = datetime.now().astimezone()

    checks = []
    for fn in (check_A, check_B, check_C, check_D, check_E, check_F, check_I):
        checks.extend(fn(cfg))
    checks.extend(check_G(cfg))
    checks.extend(check_H(cfg, out_dir))

    for c in checks:
        print("[%s] %-32s %s" % ("PASS" if c["pass"] else "FAIL", c["case"],
                                 {k: v for k, v in c.items() if k not in ("case", "pass")}))

    demo_info = None
    if not args.skip_demo:
        demo_info = demo(cfg, out_dir, {"run": out_dir.name})
        print("\n演示（附件1 局部）：", demo_info["counts"],
              "S1 有效率 %.2f%% / S2 %.2f%%" % (100 * demo_info["s1_ok_fraction"],
                                                 100 * demo_info["s2_ok_fraction"]),
              "重载不一致 %d" % demo_info["reload_mismatches"])
        ok_reload = demo_info["reload_mismatches"] == 0
        checks.append({"case": "J:demo_save_reload", "mismatches": demo_info["reload_mismatches"],
                       "pass": bool(ok_reload)})

    all_pass = all(c["pass"] for c in checks)
    summary = {
        "step": 2, "config": str(R.CONFIG_PATH), "config_version": cfg["config_version"],
        "started": started.isoformat(timespec="seconds"),
        "ended": datetime.now().astimezone().isoformat(timespec="seconds"),
        "tolerance": cfg["engineering_tolerance"],
        "checks": checks, "all_pass": bool(all_pass), "demo": demo_info,
    }
    (out_dir / "step2_checks.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    print("\n第2步验收: %s" % ("PASS" if all_pass else "FAIL"))
    return 0 if all_pass else 1


if __name__ == "__main__":
    sys.exit(main())
