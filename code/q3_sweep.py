# -*- coding: utf-8 -*-
"""Q3 固定跨度扫描（8/12/16/30 s）：SUG 组合与 PB，十折留出。"""
import csv
import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import q3_io as IO  # noqa: E402
from q3_run import (START_S, fit_model, fit_prep, label_at, leading_boundary,  # noqa: E402
                    metrics, pack, raw_anchor)

PROJECT_ROOT = Path(__file__).resolve().parents[1]
HORIZONS = [8.0, 12.0, 16.0, 30.0]


def sug_rows(labels, raws, feats, heats, gas, H):
    Xs, ds = [], []
    for v in heats:
        yv = label_at(labels[v]["g_" + gas], labels[v]["usable_" + gas], labels[v]["t"], H)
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


def main():
    cfg = IO.load_config()
    out = (PROJECT_ROOT / "results/q3/run3_sweep").resolve()
    out.mkdir(parents=True, exist_ok=True)
    cache = PROJECT_ROOT / "results/q3/cache"
    heats = cfg["split"]["heats"]
    grids = cfg["split"]["grids"]
    grid_of = {h: ("A" if h in grids["A"] else "B") for h in heats}
    feats, labels, raws = {}, {}, {}
    for h in heats:
        z = np.load(cache / ("heat%02d_features.npz" % h), allow_pickle=True)
        feats[h] = {"X": z["X"].astype(np.float32)}
        labels[h] = IO.read_q2_labels(h, cfg)
        raws[h] = IO.read_raw_gas(h)
    rows = []
    t0 = time.time()
    for H in HORIZONS:
        for h in heats:
            train = [v for v in heats if v != h]
            grp = [v for v in train if grid_of[v] == grid_of[h]]
            for gas in ("co2", "co"):
                raw_h = raws[h]["co2" if gas == "co2" else "co"]
                te = pack([h], feats, labels, gas, H)
                if te is None:
                    continue
                Xte, yte, _, idx_te = te
                V_te, anchor = raw_anchor(raw_h, idx_te)
                Xs_te = np.concatenate([Xte, V_te], axis=1)
                st = sug_rows(labels, raws, feats, train, gas, H)
                if st is None:
                    continue
                prep = fit_prep(st[0], st[2])
                m = fit_model(prep["transform"](st[0]), st[1], st[2], cfg)
                p_over = np.clip(anchor + m.predict(prep["transform"](Xs_te)), 0, None)
                gt = sug_rows(labels, raws, feats, grp, gas, H) if grp else None
                if gt is not None:
                    prep_g = fit_prep(gt[0], gt[2])
                    mg = fit_model(prep_g["transform"](gt[0]), gt[1], gt[2], cfg)
                    p_grp = np.clip(anchor + mg.predict(prep_g["transform"](Xs_te)), 0, None)
                else:
                    p_grp = p_over.copy()
                g = float(cfg["mix"]["gamma"])
                p_mix = np.clip((1 - g) * p_over + g * p_grp, 0, None)
                b = leading_boundary(raw_h)
                t_te = labels[h]["t"][idx_te]
                base = np.isfinite(yte) & (t_te >= START_S)
                cond = base & (t_te + H >= b)
                for name, pred in (("SUG_mix", p_mix), ("PB", anchor)):
                    for dom, mask in (("cond", cond), ("full", base)):
                        mm = metrics(pred, yte, mask)
                        pbm = metrics(anchor, yte, mask)
                        rows.append({"H": H, "heat": h, "gas": gas, "model": name,
                                     "domain": dom, "n": mm["n"], "MAE": mm["MAE"],
                                     "RMSE": mm["RMSE"],
                                     "skill": (1 - mm["MAE"] / pbm["MAE"]) if (mm["MAE"] and pbm["MAE"]) else None})
        print("H=%g 完成，累计 %.0fs" % (H, time.time() - t0))
    keys = ["H", "heat", "gas", "model", "domain", "n", "MAE", "RMSE", "skill"]
    with open(out / "sweep.csv", "w", newline="", encoding="utf-8-sig") as fh:
        w = csv.DictWriter(fh, fieldnames=keys, extrasaction="ignore")
        w.writeheader(); w.writerows(rows)
    print("->", out)


if __name__ == "__main__":
    main()
