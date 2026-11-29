# -*- coding: utf-8 -*-
"""Q3 必要消融（H=20）：U（仅氧耗/时间）与 G（仅已到达烟气），回答光谱增量。"""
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


def g_pack(labels, raws, heats, gas, H):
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
        Xs.append(Vv[good])
        ds.append(yv[idx][good] - gv[good])
    if not Xs:
        return None
    n_v = [len(d) for d in ds]
    K = len(n_v); N = sum(n_v)
    w = np.concatenate([np.full(n, N / (K * n)) for n in n_v])
    return np.concatenate(Xs), np.concatenate(ds), w


def main():
    cfg = IO.load_config()
    out = (PROJECT_ROOT / "results/q3/run2_ablate").resolve()
    out.mkdir(parents=True, exist_ok=True)
    cache = PROJECT_ROOT / "results/q3/cache"
    heats = cfg["split"]["heats"]
    H = cfg["labels"]["H_fixed"]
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
        for gas in ("co2", "co"):
            raw_h = raws[h]["co2" if gas == "co2" else "co"]
            tr = pack(train, feats, labels, gas, H)
            te = pack([h], feats, labels, gas, H)
            if tr is None or te is None:
                continue
            Xtr, ytr, wtr, _ = tr
            Xte, yte, _, idx_te = te
            V_te, anchor = raw_anchor(raw_h, idx_te)
            b = leading_boundary(raw_h)
            t_te = labels[h]["t"][idx_te]
            base = np.isfinite(yte) & (t_te >= START_S)
            cond = base & (t_te + H >= b)

            # U：仅氧耗/时间
            prep_u = fit_prep(Xtr[:, 147:150], wtr)
            m_u = fit_model(prep_u["transform"](Xtr[:, 147:150]), ytr, wtr, cfg)
            p_u = np.clip(m_u.predict(prep_u["transform"](Xte[:, 147:150])), 0, None)

            # G：仅已到达烟气，预测增量
            gt = g_pack(labels, raws, train, gas, H)
            if gt is not None:
                prep_g = fit_prep(gt[0], gt[2])
                m_g = fit_model(prep_g["transform"](gt[0]), gt[1], gt[2], cfg)
                p_g = np.clip(anchor + m_g.predict(prep_g["transform"](V_te)), 0, None)
            else:
                p_g = np.full(len(yte), np.nan)

            for name, pred in (("U", p_u), ("G", p_g)):
                for dom, mask in (("cond", cond), ("full", base)):
                    mm = metrics(pred, yte, mask)
                    pbm = metrics(anchor, yte, mask)
                    rows.append({"heat": h, "gas": gas, "model": name, "domain": dom,
                                 "n": mm["n"], "MAE": mm["MAE"], "RMSE": mm["RMSE"],
                                 "PB": pbm["MAE"],
                                 "skill": (1 - mm["MAE"] / pbm["MAE"]) if (mm["MAE"] and pbm["MAE"]) else None})
        print("折 %d 完成 %.1fs" % (h, time.time() - t0))
    keys = ["heat", "gas", "model", "domain", "n", "MAE", "RMSE", "PB", "skill"]
    with open(out / "ablate.csv", "w", newline="", encoding="utf-8-sig") as fh:
        w = csv.DictWriter(fh, fieldnames=keys, extrasaction="ignore")
        w.writeheader(); w.writerows(rows)
    print("->", out)


if __name__ == "__main__":
    main()
