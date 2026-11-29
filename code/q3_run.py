# -*- coding: utf-8 -*-
"""Q3 核心训练与评价：十折留出、SU 整体/同组组合、SUG 对照、PB 基线。"""
import argparse
import csv
import json
import sys
import time
from pathlib import Path

import numpy as np
from sklearn.ensemble import HistGradientBoostingRegressor

sys.path.insert(0, str(Path(__file__).resolve().parent))
import q3_io as IO  # noqa: E402

PROJECT_ROOT = Path(__file__).resolve().parents[1]
START_S = 5.0


def label_at(g, usable, t, H):
    dt = t[1] - t[0]
    tau = t + H
    k = np.floor(tau / dt).astype(int)
    ok = (k >= 0) & (k + 1 < len(t)) & (tau <= t[-1] + 1e-9) & (tau >= t[0])
    kk = np.clip(k, 0, len(t) - 2)
    valid = ok & usable[kk] & usable[kk + 1]
    frac = (tau - t[kk]) / dt
    y = g[kk] + (g[kk + 1] - g[kk]) * frac
    y[~valid] = np.nan
    return y


def leading_boundary(raw):
    g = np.asarray(raw, dtype=float)
    finite_pos = np.isfinite(g) & (g > 0)
    if not finite_pos.any():
        return np.inf
    k = int(np.argmax(finite_pos))
    if np.any(~np.isfinite(g[:k])) or np.any(g[:k] < 0):
        return 0.0
    return k * 0.5


def fold_constant(h, gas, windows, cfg):
    dev = [v for v in cfg["labels"]["dev_heats"] if v != h]
    pooled, sources = [], 0
    for v in dev:
        taus = windows[gas].get(v, [])
        if taus:
            sources += 1
            pooled.extend(taus)
    if sources < 2 or not pooled:
        return None, {"reason": "insufficient_sources", "sources": sources}
    c = float(np.median(pooled))
    if not np.isfinite(c) or c < cfg["labels"]["min_delay_s"]:
        return None, {"reason": "invalid_constant", "sources": sources, "median": c}
    return c, {"sources": sources, "n_windows": len(pooled), "median": c}


def fit_prep(X, w):
    med = np.nanmedian(X, axis=0)
    med = np.where(np.isfinite(med), med, 0.0)
    cols = np.isnan(X).any(axis=0)

    def transform(A):
        Xi = np.where(np.isnan(A), med, A)
        ind = np.isnan(A[:, cols]).astype(np.float32)
        return np.concatenate([Xi, ind], axis=1)

    Z = transform(X).astype(np.float64)
    mu = np.average(Z, axis=0, weights=w)
    var = np.average((Z - mu) ** 2, axis=0, weights=w)
    sd = np.sqrt(np.maximum(var, 0.0))
    sd[sd < 1e-12] = 1.0
    return {"transform": lambda A: (transform(A) - mu) / sd}


def fit_model(X, y, w, cfg):
    m = cfg["model"]
    md = HistGradientBoostingRegressor(
        max_iter=int(m["max_iter"]), learning_rate=float(m["learning_rate"]),
        max_leaf_nodes=int(m["max_leaf_nodes"]), min_samples_leaf=int(m["min_samples_leaf"]),
        l2_regularization=float(m["l2_regularization"]), early_stopping=False,
        random_state=int(m["random_state"]))
    md.fit(X, y, sample_weight=w)
    return md


def pack(heats, feats, labels, gas, H):
    Xs, ys, idxs = [], [], []
    for v in heats:
        y = label_at(labels[v]["g_" + gas], labels[v]["usable_" + gas], labels[v]["t"], H)
        ok = (labels[v]["t"] >= START_S) & np.isfinite(y)
        if not ok.any():
            continue
        Xs.append(feats[v]["X"][ok])
        ys.append(y[ok])
        idxs.append(np.where(ok)[0])
    if not Xs:
        return None
    n_v = [len(y) for y in ys]
    K = len(n_v)
    N = sum(n_v)
    w = np.concatenate([np.full(n, N / (K * n)) for n in n_v])
    return np.concatenate(Xs), np.concatenate(ys), w, np.concatenate(idxs)


def raw_anchor(raw, idx):
    g = np.asarray(raw, dtype=float)[idx]
    gbar = np.full(len(g), np.nan)
    for i, k in enumerate(idx):
        w0 = raw[max(0, k - 10):k + 1]
        if np.isfinite(w0).any():
            gbar[i] = np.nanmean(w0)
    dg = np.full(len(g), np.nan)
    ok = idx >= 10
    dg[ok] = (raw[idx[ok]] - raw[idx[ok] - 10]) / 5.0
    return np.column_stack([g, gbar, dg]), g


def metrics(pred, y, mask):
    m = mask & np.isfinite(pred)
    if not m.any():
        return {"n": 0, "MAE": np.nan, "RMSE": np.nan}
    e = pred[m] - y[m]
    return {"n": int(m.sum()), "MAE": float(np.mean(np.abs(e))), "RMSE": float(np.sqrt(np.mean(e ** 2)))}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--output", default="results/q3/run1_core")
    ap.add_argument("--tasks", nargs="+", default=["H20", "Q2"])
    ap.add_argument("--test-heats", nargs="+", type=int, default=None)
    args = ap.parse_args()
    cfg = IO.load_config()
    out = (PROJECT_ROOT / args.output).resolve()
    out.mkdir(parents=True, exist_ok=True)
    cache = PROJECT_ROOT / "results/q3/cache"
    heats_all = cfg["split"]["heats"]
    test_heats = args.test_heats or heats_all
    grids = cfg["split"]["grids"]
    grid_of = {h: ("A" if h in grids["A"] else "B") for h in heats_all}
    windows = IO.load_delay_windows(cfg)

    feats, labels, raws = {}, {}, {}
    for h in heats_all:
        z = np.load(cache / ("heat%02d_features.npz" % h), allow_pickle=True)
        feats[h] = {"X": z["X"].astype(np.float32)}
        labels[h] = IO.read_q2_labels(h, cfg)
        raws[h] = IO.read_raw_gas(h)
    print("载入完成：", len(feats), "炉")

    rows, detail = [], []
    t0 = time.time()
    for h in test_heats:
        train = [v for v in heats_all if v != h]
        for gas in ("co2", "co"):
            raw_h = raws[h]["co2" if gas == "co2" else "co"]
            for task in args.tasks:
                if task == "H20":
                    H = cfg["labels"]["H_fixed"]
                    info = {"kind": "fixed", "H": H}
                else:
                    H, cinfo = fold_constant(h, gas, windows, cfg)
                    if H is None:
                        rows.append({"heat": h, "gas": gas, "task": task, "model": "NA",
                                     "domain": "cond", "n": 0, "MAE": None, "RMSE": None,
                                     "cover": None, "skill": None, "H": None,
                                     "note": json.dumps(cinfo, ensure_ascii=False)})
                        continue
                    info = {"kind": "q2_constant", **cinfo}
                tr = pack(train, feats, labels, gas, H)
                te = pack([h], feats, labels, gas, H)
                if tr is None or te is None:
                    rows.append({"heat": h, "gas": gas, "task": task, "model": "NA",
                                 "domain": "cond", "n": 0, "MAE": None, "RMSE": None,
                                 "cover": None, "skill": None, "H": H, "note": "no_rows"})
                    continue
                Xtr, ytr, wtr, _ = tr
                Xte, yte, _, idx_te = te
                prep = fit_prep(Xtr, wtr)
                Ztr, Zte = prep["transform"](Xtr), prep["transform"](Xte)
                m_over = fit_model(Ztr, ytr, wtr, cfg)
                p_over = np.clip(m_over.predict(Zte), 0, None)
                grp = [v for v in train if grid_of[v] == grid_of[h]]
                if grp:
                    gt = pack(grp, feats, labels, gas, H)
                    prep_g = fit_prep(gt[0], gt[2])
                    m_grp = fit_model(prep_g["transform"](gt[0]), gt[1], gt[2], cfg)
                    p_grp = np.clip(m_grp.predict(prep_g["transform"](Xte)), 0, None)
                else:
                    p_grp = p_over.copy()
                gamma = float(cfg["mix"]["gamma"])
                p_mix = np.clip((1 - gamma) * p_over + gamma * p_grp, 0, None)

                # SUG
                V_te, anchor = raw_anchor(raw_h, idx_te)
                Xs_te = np.concatenate([Xte, V_te], axis=1)

                def sug_pack(heats_sub):
                    Xs, ds = [], []
                    for v in heats_sub:
                        yv = label_at(labels[v]["g_" + gas], labels[v]["usable_" + gas],
                                      labels[v]["t"], H)
                        ok = (labels[v]["t"] >= START_S) & np.isfinite(yv)
                        if not ok.any():
                            continue
                        idx = np.where(ok)[0]
                        rawv = raws[v]["co2" if gas == "co2" else "co"]
                        Vv, gv = raw_anchor(rawv, idx)
                        good = np.isfinite(gv)
                        if not good.any():
                            continue
                        Xs.append(np.concatenate([feats[v]["X"][idx][good], Vv[good]], axis=1))
                        ds.append(yv[idx][good] - gv[good])
                    if not Xs:
                        return None
                    n_v = [len(d) for d in ds]
                    K = len(n_v); N = sum(n_v)
                    w = np.concatenate([np.full(n, N / (K * n)) for n in n_v])
                    return np.concatenate(Xs), np.concatenate(ds), w

                st = sug_pack(train)
                if st is not None:
                    prep_s = fit_prep(st[0], st[2])
                    m_sug = fit_model(prep_s["transform"](st[0]), st[1], st[2], cfg)
                    p_sug = np.clip(anchor + m_sug.predict(prep_s["transform"](Xs_te)), 0, None)
                    sg = sug_pack(grp) if grp else None
                    if sg is not None:
                        prep_sg = fit_prep(sg[0], sg[2])
                        m_sg = fit_model(prep_sg["transform"](sg[0]), sg[1], sg[2], cfg)
                        p_sg = np.clip(anchor + m_sg.predict(prep_sg["transform"](Xs_te)), 0, None)
                    else:
                        p_sg = p_sug.copy()
                    p_sug_mix = np.clip((1 - gamma) * p_sug + gamma * p_sg, 0, None)
                else:
                    p_sug_mix = np.full(len(yte), np.nan)

                b = leading_boundary(raw_h)
                base = np.isfinite(yte) & (labels[h]["t"][idx_te] >= START_S)
                cond = base & (labels[h]["t"][idx_te] + H >= b)
                preds = {"SU_mix": p_mix, "SU_overall": p_over, "SUG_mix": p_sug_mix, "PB": anchor}
                for name, pred in preds.items():
                    for dom, mask in (("cond", cond), ("full", base)):
                        mm = metrics(pred, yte, mask)
                        pbm = metrics(anchor, yte, mask)
                        skill = (1 - mm["MAE"] / pbm["MAE"]) if (np.isfinite(mm["MAE"]) and np.isfinite(pbm["MAE"]) and pbm["MAE"] > 0) else None
                        rows.append({"heat": h, "gas": gas, "task": task, "model": name,
                                     "domain": dom, "n": mm["n"], "MAE": mm["MAE"],
                                     "RMSE": mm["RMSE"],
                                     "cover": (mm["n"] / int((labels[h]["t"][idx_te] + H <= labels[h]["t"][-1]).sum())) if len(idx_te) else None,
                                     "skill": skill, "H": H,
                                     "note": json.dumps(info, ensure_ascii=False)})
                detail.append({"heat": h, "gas": gas, "task": task, "H": H,
                               "n_train": int(len(ytr)), "n_test": int(base.sum()), "b": b,
                               "constant": info})
        print("折 %d 完成，累计 %.1fs" % (h, time.time() - t0))

    keys = ["heat", "gas", "task", "model", "domain", "n", "MAE", "RMSE", "cover", "skill", "H", "note"]
    with open(out / "metrics.csv", "w", newline="", encoding="utf-8-sig") as fh:
        w = csv.DictWriter(fh, fieldnames=keys, extrasaction="ignore")
        w.writeheader(); w.writerows(rows)
    (out / "detail.json").write_text(json.dumps(detail, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    (out / "config_used.json").write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")
    print("->", out)


if __name__ == "__main__":
    main()
