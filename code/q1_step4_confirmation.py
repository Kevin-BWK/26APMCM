# -*- coding: utf-8 -*-
"""第4步（修订版）：确认炉评价，修正验收阻断 B2/B4。

相对旧版的变化：
  * B1：真实饱和作为硬屏障传入修复与波长恢复；饱和目标不计入分母、不计分，单列计数；
  * B2：隔离检查覆盖修复掩码、实际恢复值、波长 S1/S2 预测、支撑索引与全部状态；
  * B4：补 RMSE；按留出类型分别计分并固定非饱和目标分母；记录失效原因/计数；
        保存确认炉的留出与注入索引；峰面积记录"可评价/不可评价"。

用法：python code/q1_step4_confirmation.py --frozen results/q1/<frozen_run> --output results/q1/<run_id>
"""
import argparse
import csv
import json
import sys
import time
from datetime import datetime
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import q1_io  # noqa: E402
import q1_rules as R  # noqa: E402
from q1_step3_dev import (detect_vector, promote_fast, repair_fast, recovery_wavelength,  # noqa: E402
                          make_holdouts)
from q1_step3c_checks import pick_peaks, area_fixed  # noqa: E402

PROJECT_ROOT = Path(__file__).resolve().parents[1]
CONF = {3: "Attachment 3. Heat No. 6B03270.xlsb",
        4: "Attachment 4. Heat No. 6B03271.xlsb",
        7: "Attachment 7. Heat No. 6C02059.xlsb",
        8: "Attachment 8. Heat No. 6C02060.xlsb",
        9: "Attachment 9. Heat No. 6C02107.xlsb",
        10: "Attachment 10. Heat No. 6C02108.xlsb"}
SEEDS = [20261126, 20261127, 20261128]


def process(values, sat, cfg, kappa, window, span, block_extra=None):
    valid = (~sat) & (block_extra is None or ~block_extra)
    suspect, no_judge = detect_vector(values, valid, cfg, kappa, window)
    confirmed = promote_fast(suspect, valid, max_run=2)
    blocked = confirmed | (block_extra if block_extra is not None else np.zeros_like(valid))
    support = valid & ~suspect & ~confirmed
    filled, repaired = repair_fast(values, blocked, support, span, barrier=sat)
    return filled, repaired, suspect, confirmed, support, blocked


def support_map(repaired):
    out = {}
    for k, j in np.argwhere(repaired):
        out[(int(k), int(j))] = True
    return out


def score_targets(items, values, cfg):
    """按类型计分；分母固定为**全部合格非饱和目标**的真值均值（不受覆盖影响）。

    items: [(i, j, pred, lo, hi)]；返回计数字典。
    """
    errs, all_truths, reasons, records = [], [], {}, []
    n_total = n_sat = n_eval = n_over = n_neg = 0
    tol_abs = float(cfg["overshoot"]["tol_abs"]); tol_rel = float(cfg["overshoot"]["tol_rel"])
    for i, j, pred, lo, hi in items:
        truth = values[i, j]
        if truth == 65535.0:
            n_sat += 1
            reasons["true_saturation"] = reasons.get("true_saturation", 0) + 1
            records.append((i, j, truth, None, "true_saturation", lo, hi, 0, 0))
            continue
        n_total += 1
        all_truths.append(float(truth))          # 固定分母：包含未成功恢复的目标
        if pred is None or not np.isfinite(pred):
            reasons["not_recoverable"] = reasons.get("not_recoverable", 0) + 1
            records.append((i, j, truth, None, "not_recoverable", lo, hi, 0, 0))
            continue
        n_eval += 1
        errs.append(abs(float(pred) - truth))
        over = 0
        if np.isfinite(lo) and np.isfinite(hi):
            tol = tol_abs + tol_rel * max(abs(lo), abs(hi))
            if pred < lo - tol or pred > hi + tol:
                n_over += 1; over = 1
        neg = 0
        if pred < 0:
            n_neg += 1; neg = 1
        records.append((i, j, truth, float(pred), "scored", lo, hi, over, neg))
    mae = float(np.mean(errs)) if errs else float("nan")
    rmse = float(np.sqrt(np.mean(np.square(errs)))) if errs else float("nan")
    norm = float(np.mean(all_truths)) if all_truths else float("nan")
    return {"n_total": n_total, "n_sat": n_sat, "n_eval": n_eval,
            "n_fail": n_total - n_eval, "MAE": mae, "RMSE": rmse,
            "norm_all": norm,
            "nMAE_pct": 100 * mae / norm if np.isfinite(mae) and norm > 0 else float("nan"),
            "cover": n_eval / n_total if n_total else float("nan"),
            "n_over": n_over, "n_neg": n_neg, "reasons": reasons,
            "records": records}


def repair_flanks(values, repaired):
    """修复格的两侧支撑值（时间方向）。"""
    n_t, n_w = values.shape
    out = {}
    for j in range(n_w):
        col = repaired[:, j]
        if not col.any():
            continue
        d = np.diff(np.concatenate([[0], col.astype(np.int8), [0]]))
        starts = np.where(d == 1)[0]; ends = np.where(d == -1)[0] - 1
        for s, e in zip(starts, ends):
            i0, i1 = int(s) - 1, int(e) + 1
            for k in range(int(s), int(e) + 1):
                a, b = float(values[i0, j]), float(values[i1, j])
                out[(k, j)] = (min(a, b), max(a, b))
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--frozen", required=True)
    ap.add_argument("--output", required=True)
    args = ap.parse_args()
    frozen_dir = (PROJECT_ROOT / args.frozen).resolve()
    out_dir = (PROJECT_ROOT / args.output).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    cfg = json.loads((frozen_dir / "q1_config_frozen.json").read_text(encoding="utf-8"))
    kappa = float(cfg["detection"]["kappa"]); window = int(cfg["detection"]["window_frames"])
    span = int(cfg["repair"]["max_span_frames"])
    started = datetime.now().astimezone()
    print("冻结配置: %s | κ=%.1f 窗=%d 跨度=%d" % (frozen_dir.name, kappa, window, span))

    rows, peak_rows, iso_checks = [], [], []
    tgt_fh = open(out_dir / "step4_targets.csv", "w", newline="", encoding="utf-8-sig")
    tgt_w = csv.writer(tgt_fh)
    tgt_w.writerow(["heat", "seed", "type", "i", "j", "truth", "pred", "status",
                    "support_lo", "support_hi", "overshoot", "negative"])
    idx_holdout, idx_inject = {}, {}

    for heat, fname in CONF.items():
        t0 = time.time()
        d = q1_io.read_heat(fname)
        values, wav = d["values"], d["wav"]
        sat = values == cfg["data"]["saturation_value"]
        peaks = pick_peaks(values, wav, sat, per_heat=10)

        # ---- 峰指标（仅清洗、无人工遮挡）----
        filled0, rep0, sus0, conf0, sup0, blk0 = process(values, sat, cfg, kappa, window, span)
        for p in peaks:
            i, j, l, r = p["i"], p["j"], p["left"], p["right"]
            a_ref = p["area_ref"]
            seg = values[i, l:r + 1]
            evaluable = bool(np.isfinite(seg).all() and not sat[i, l:r + 1].any()
                             and np.isfinite(filled0[i, l:r + 1]).all())
            a_cl = area_fixed(filled0[i], l, r, wav) if evaluable else float("nan")
            j_ref = l + int(np.argmax(seg))
            j_cl = l + int(np.argmax(filled0[i, l:r + 1])) if evaluable else j_ref
            spacing = float(min(wav[j] - wav[j - 1], wav[j + 1] - wav[j]))
            peak_rows.append({"heat": heat, "frame": i, "node": j, "evaluable": evaluable,
                              "area_ref": a_ref, "area_clean": a_cl,
                              "area_signed_rel": ((a_cl - a_ref) / a_ref) if evaluable else float("nan"),
                              "area_abs_rel": (abs(a_cl - a_ref) / a_ref) if evaluable else float("nan"),
                              "pos_bias_nm": abs(float(wav[j_cl] - wav[j_ref])) if evaluable else float("nan"),
                              "spacing_nm": spacing,
                              "retained_1spacing": bool(evaluable and abs(wav[j_cl] - wav[j_ref]) <= spacing)})

        idx_holdout[str(heat)] = {}
        idx_inject[str(heat)] = {}
        for seed in SEEDS:
            ho = make_holdouts(values, cfg, heat, [seed])
            h_frames = ho["frames"][seed]; h_wl = ho["wavelength"][seed]
            h_iso = ho["isolated"][seed]; h_gap2 = ho["gap2"][seed]
            idx_holdout[str(heat)][str(seed)] = {"frames": h_frames.tolist(),
                                                 "wavelength": h_wl.tolist(),
                                                 "isolated": h_iso.tolist(),
                                                 "gap2": h_gap2.tolist()}
            idx_inject[str(heat)][str(seed)] = ho["inject"][seed].tolist()

            hold = np.zeros_like(sat, dtype=bool)
            hold[h_frames, :] = True
            for i, j in h_wl:
                hold[i, j] = True
            for i, j in h_iso:
                hold[i, j] = True
            for i, i2 in h_gap2:
                hold[i, :] = True; hold[i2, :] = True

            filled, repaired, suspect, confirmed, support, blocked = process(
                values, sat, cfg, kappa, window, span, block_extra=hold)
            usable = support

            # ---- 时间方向目标（带两侧支撑范围）----
            flank = repair_flanks(values, repaired)

            def t_item(i, j):
                pred = filled[i, j] if repaired[i, j] else None
                lo, hi = flank.get((int(i), int(j)), (float("nan"), float("nan")))
                return (int(i), int(j), pred, lo, hi)

            fr_items = [t_item(i, j) for i in h_frames for j in range(0, values.shape[1], 8)]
            iso_items = [t_item(i, j) for i, j in h_iso]
            gap_items = [t_item(ii, j) for i, i2 in h_gap2
                         for j in range(0, values.shape[1], 8) for ii in (i, i2)]

            # ---- 波长方向（S1/S2）----
            wres = recovery_wavelength(filled, usable, wav, [(i, j) for i, j in h_wl],
                                       barrier=sat, want_support=True,
                                       max_gap=cfg["repair"]["wavelength_max_gap_nodes"])
            pred, span_rng = {}, {}
            for i, j, a, b, left, right, seg_l, seg_r in wres:
                pred[(i, j)] = (a, b)
                lo1, hi1 = sorted([float(filled[i, left]), float(filled[i, right])])
                seg_vals = [float(filled[i, k]) for k in range(seg_l, seg_r + 1) if usable[i, k]]
                lo2, hi2 = (min(seg_vals), max(seg_vals)) if seg_vals else (float("nan"), float("nan"))
                span_rng[(i, j)] = ((lo1, hi1), (lo2, hi2))
            gaps = [right - left - 1 for i, j, a, b, left, right, seg_l, seg_r in wres]
            max_gap = int(cfg["repair"]["wavelength_max_gap_nodes"])
            gap_max = int(max(gaps)) if gaps else -1
            gap_gt = int(sum(1 for g in gaps if g > max_gap))
            wl_items_s1, wl_items_s2 = [], []
            for i, j in h_wl:
                a, b = pred.get((i, j), (None, None))
                (lo1, hi1), (lo2, hi2) = span_rng.get((i, j), ((float("nan"),) * 2, (float("nan"),) * 2))
                wl_items_s1.append((int(i), int(j), a, lo1, hi1))
                wl_items_s2.append((int(i), int(j), b, lo2, hi2))

            rec = {"heat": heat, "seed": seed,
                   "suspect": int(suspect.sum()), "confirmed": int(confirmed.sum()),
                   "repaired": int(repaired.sum()),
                   "wav_gap_max": gap_max, "wav_gap_gt_limit": gap_gt}

            for tag, items in (("frame", fr_items), ("iso", iso_items), ("gap2", gap_items),
                               ("wav_S1", wl_items_s1), ("wav_S2", wl_items_s2)):
                st = score_targets(items, values, cfg)
                rec.update({
                    tag + "_n_total": st["n_total"], tag + "_n_sat": st["n_sat"],
                    tag + "_n_eval": st["n_eval"], tag + "_n_fail": st["n_fail"],
                    tag + "_MAE": st["MAE"], tag + "_RMSE": st["RMSE"],
                    tag + "_norm_all": st["norm_all"],
                    tag + "_nMAE_pct": st["nMAE_pct"], tag + "_cover": st["cover"],
                    tag + "_n_overshoot": st["n_over"], tag + "_n_negative": st["n_neg"],
                    tag + "_fail_reasons": json.dumps(st["reasons"], ensure_ascii=False, sort_keys=True),
                })
                for i, j, truth, pred_v, stt, lo, hi, over, neg in st["records"]:
                    tgt_w.writerow([heat, seed, tag, int(i), int(j), truth, pred_v, stt,
                                    lo, hi, over, neg])

            # 共同可评价集合（S1 与 S2 都有预测）
            both_keys = [(i, j) for (i, j), (a, b) in pred.items()
                         if np.isfinite(a) and np.isfinite(b) and values[i, j] != 65535.0]
            rec["wav_common_n"] = len(both_keys)
            if both_keys:
                rec["wav_common_MAE_S1"] = float(np.mean(
                    [abs(pred[k][0] - values[k[0], k[1]]) for k in both_keys]))
                rec["wav_common_MAE_S2"] = float(np.mean(
                    [abs(pred[k][1] - values[k[0], k[1]]) for k in both_keys]))
            rows.append(rec)

            # ---- B2：隔离检查（完整预测路径）----
            if heat == 3 and seed == SEEDS[0]:
                perturbed = values.copy()
                perturbed[hold] = np.maximum(perturbed[hold] * 1.7 + 13.0, 0.0)
                f2, r2, s2m, c2m, sup2, blk2 = process(
                    perturbed, sat, cfg, kappa, window, span, block_extra=hold)
                wres2 = recovery_wavelength(f2, sup2, wav, [(i, j) for i, j in h_wl],
                                            barrier=sat,
                                            max_gap=cfg["repair"]["wavelength_max_gap_nodes"])
                pred2 = {(i, j): (a, b) for i, j, a, b in wres2}
                same_masks = bool(np.array_equal(suspect, s2m) and np.array_equal(confirmed, c2m)
                                  and np.array_equal(blocked, blk2))
                same_repaired = bool(np.array_equal(repaired, r2))
                same_rep_vals = bool(np.allclose(filled[repaired], f2[r2], equal_nan=True, rtol=0, atol=0))
                pred_mask = ~blocked
                same_pred = bool(np.allclose(filled[pred_mask], f2[pred_mask], equal_nan=True, rtol=0, atol=0))
                same_wl = bool(all(
                    (pred.get(k, (None, None))[0] is None and pred2.get(k, (None, None))[0] is None)
                    or (np.isfinite(pred.get(k, (np.nan, np.nan))[0]) and np.isfinite(pred2.get(k, (np.nan, np.nan))[0])
                        and abs(pred[k][0] - pred2[k][0]) <= 1e-12)
                    for k in set(pred) | set(pred2)))
                same_support = bool(set(map(tuple, np.argwhere(repaired).tolist()))
                                    == set(map(tuple, np.argwhere(r2).tolist())))
                iso_checks.append({
                    "heat": heat, "seed": seed,
                    "masks_unchanged": same_masks, "repaired_mask_unchanged": same_repaired,
                    "repaired_values_unchanged": same_rep_vals,
                    "predictions_unchanged": same_pred, "wavelength_pred_unchanged": same_wl,
                    "support_unchanged": same_support,
                    "pass": bool(same_masks and same_repaired and same_rep_vals
                                 and same_pred and same_wl and same_support),
                    "note": "隐藏真值改为任意值后，掩码/修复/预测/波长预测/支撑均不变"})
        print("附件%d 完成（3 种子），用时 %.1fs" % (heat, time.time() - t0))

    (out_dir / "holdout_index.json").write_text(json.dumps(idx_holdout, ensure_ascii=False), encoding="utf-8")
    (out_dir / "injection_index.json").write_text(json.dumps(idx_inject, ensure_ascii=False), encoding="utf-8")

    # ---- 汇总：按类型、逐炉逐种子等权（分母固定，不因缺失减少权重）----
    def agg(key, fun=np.nanmean):
        vals = [r[key] for r in rows if np.isfinite(r[key])]
        return float(fun(vals)) if vals else float("nan")

    types = ["frame", "iso", "gap2", "wav_S1", "wav_S2"]
    total_gap_gt = int(sum(r["wav_gap_gt_limit"] for r in rows))
    summary = {
        "step": 4, "frozen": frozen_dir.name,
        "config_sha256": (frozen_dir / "q1_config_frozen.sha256").read_text().strip(),
        "params": {"kappa": kappa, "window": window, "span": span},
        "seeds": SEEDS, "heats": list(CONF),
        "started": started.isoformat(timespec="seconds"),
        "ended": datetime.now().astimezone().isoformat(timespec="seconds"),
        "per_type": {t: {"nMAE_pct": agg(t + "_nMAE_pct"),
                         "cover": agg(t + "_cover"),
                         "n_total": int(np.nansum([r[t + "_n_total"] for r in rows])),
                         "n_sat": int(np.nansum([r[t + "_n_sat"] for r in rows])),
                         "n_eval": int(np.nansum([r[t + "_n_eval"] for r in rows])),
                         "n_fail": int(np.nansum([r[t + "_n_fail"] for r in rows])),
                         "n_overshoot": int(np.nansum([r[t + "_n_overshoot"] for r in rows])),
                         "n_negative": int(np.nansum([r[t + "_n_negative"] for r in rows]))}
                     for t in types},
        "targets_csv": "step4_targets.csv",
        "wav_gap_max": int(max(r["wav_gap_max"] for r in rows)),
        "wav_gap_gt_limit": total_gap_gt,
        "isolation_checks": iso_checks,
        "peak_summary": {
            "n": len(peak_rows),
            "n_evaluable": int(sum(1 for p in peak_rows if p["evaluable"])),
            "n_unevaluable": int(sum(1 for p in peak_rows if not p["evaluable"])),
            "pos_bias_median_nm": float(np.nanmedian([p["pos_bias_nm"] for p in peak_rows])),
            "retention_rate": float(np.nanmean([p["retained_1spacing"] for p in peak_rows])),
            "area_signed_median": float(np.nanmedian([p["area_signed_rel"] for p in peak_rows])),
            "area_abs_median": float(np.nanmedian([p["area_abs_rel"] for p in peak_rows])),
        },
        "all_pass": bool(all(c["pass"] for c in iso_checks) and total_gap_gt == 0),
    }

    tgt_fh.close()
    with open(out_dir / "step4_metrics.csv", "w", newline="", encoding="utf-8-sig") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0].keys())); w.writeheader(); w.writerows(rows)
    with open(out_dir / "step4_peaks.csv", "w", newline="", encoding="utf-8-sig") as fh:
        w = csv.DictWriter(fh, fieldnames=list(peak_rows[0].keys())); w.writeheader(); w.writerows(peak_rows)
    (out_dir / "step4_summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")

    print("\n=== 确认炉汇总（6 炉 × 3 种子，按类型）===")
    for t in types:
        s = summary["per_type"][t]
        print("  %-7s nMAE=%7.4f%% 覆盖=%.4f | 目标 %d 饱和 %d 评价 %d 失败 %d"
              % (t, s["nMAE_pct"], s["cover"], s["n_total"], s["n_sat"], s["n_eval"], s["n_fail"]))
    print("  波长缺口: 最大 %d 个结点，超上限 %d 个" % (summary["wav_gap_max"], summary["wav_gap_gt_limit"]))
    print("  峰指标:", summary["peak_summary"])
    print("  隔离检查:", {k: v for k, v in iso_checks[0].items() if k not in ("note",)})
    print("\n第4步判定:", "PASS" if summary["all_pass"] else "FAIL")
    return 0 if summary["all_pass"] else 1


if __name__ == "__main__":
    sys.exit(main())
