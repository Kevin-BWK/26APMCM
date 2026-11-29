# -*- coding: utf-8 -*-
"""B：SUG 去掉光谱（仅 u+v）的同结构对照，回答光谱增量。"""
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


def no_spec_pack(labels, raws, feats, heats, gas, H):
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
        Xs.append(np.concatenate([feats[v]["X"][idx][good][:, 147:150], Vv[good]], axis=1))
        ds.append(yv[idx][good] - gv[good])
    if not Xs:
        return None
    n_v = [len(d) for d in ds]
    K = len(n_v); N = sum(n_v)
    w = np.concatenate([np.full(n, N / (K * n)) for n in n_v])
    return np.concatenate(Xs), np.concatenate(ds), w


def main():
    cfg = IO.load_config()
    out = (PROJECT_ROOT / "results/q3/run6_ablate2").resolve()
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
    for h in heats:
        train = [v for v in heats if v != h]
        grp = [v for v in train if grid_of[v] == grid_of[h]]
        for gas in ("co2", "co"):
            raw_h = raws[h]["co2" if gas == "co2" else "co"]
            te = pack([h], feats, labels, gas, cfg["labels"]["H_fixed"])
            if te is None:
                continue
            _, yte, _, idx_te = te
            V_te, anchor = raw_anchor(raw_h, idx_te)
            X_te = np.concatenate([feats[h]["X"][idx_te][:, 147:150], V_te], axis=1)
            tr = no_spec_pack(labels, raws, feats, train, gas, cfg["labels"]["H_fixed"])
            if tr is None:
                continue
            prep = fit_prep(tr[0], tr[2])
            m = fit_model(prep["transform"](tr[0]), tr[1], tr[2], cfg)
            p_over = np.clip(anchor + m.predict(prep["transform"](X_te)), 0, None)
            gt = no_spec_pack(labels, raws, feats, grp, gas, cfg["labels"]["H_fixed"]) if grp else None
            if gt is not None:
                prep_g = fit_prep(gt[0], gt[2])
                mg = fit_model(prep_g["transform"](gt[0]), gt[1], gt[2], cfg)
                p_grp = np.clip(anchor + mg.predict(prep_g["transform"](X_te)), 0, None)
            else:
                p_grp = p_over.copy()
            g = float(cfg["mix"]["gamma"])
            p_mix = np.clip((1 - g) * p_over + g * p_grp, 0, None)
            b = leading_boundary(raw_h)
            t_te = labels[h]["t"][idx_te]
            base = np.isfinite(yte) & (t_te >= START_S)
            cond = base & (t_te + cfg["labels"]["H_fixed"] >= b)
            for dom, mask in (("cond", cond), ("full", base)):
                mm = metrics(p_mix, yte, mask)
                pbm = metrics(anchor, yte, mask)
                rows.append({"heat": h, "gas": gas, "model": "SUG_noSpec", "domain": dom,
                             "n": mm["n"], "MAE": mm["MAE"], "RMSE": mm["RMSE"],
                             "skill": (1 - mm["MAE"] / pbm["MAE"]) if (mm["MAE"] and pbm["MAE"]) else None})
        print("折 %d 完成 %.1fs" % (h, time.time() - t0))
    keys = ["heat", "gas", "model", "domain", "n", "MAE", "RMSE", "skill"]
    with open(out / "ablate2.csv", "w", newline="", encoding="utf-8-sig") as fh:
        w = csv.DictWriter(fh, fieldnames=keys, extrasaction="ignore")
        w.writeheader(); w.writerows(rows)
    print("->", out)


if __name__ == "__main__":
    main()
