# -*- coding: utf-8 -*-
"""导出 Q3 逐点预测资产（主模型 SUG 的分量、组合、锚点与域掩码）。"""
import json
import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import q3_io as IO  # noqa: E402
from q3_run import (START_S, fit_model, fit_prep, fold_constant, label_at,  # noqa: E402
                    leading_boundary, pack, raw_anchor)

PROJECT_ROOT = Path(__file__).resolve().parents[1]


def sug_pack(labels, raws, feats, heats, gas, H):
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
    out = (PROJECT_ROOT / "results/q3/run4_assets").resolve()
    out.mkdir(parents=True, exist_ok=True)
    cache = PROJECT_ROOT / "results/q3/cache"
    heats = cfg["split"]["heats"]
    grids = cfg["split"]["grids"]
    grid_of = {h: ("A" if h in grids["A"] else "B") for h in heats}
    windows = IO.load_delay_windows(cfg)
    feats, labels, raws = {}, {}, {}
    for h in heats:
        z = np.load(cache / ("heat%02d_features.npz" % h), allow_pickle=True)
        feats[h] = {"X": z["X"].astype(np.float32)}
        labels[h] = IO.read_q2_labels(h, cfg)
        raws[h] = IO.read_raw_gas(h)
    manifest = []
    t0 = time.time()
    for task in ("H20", "Q2"):
        for h in heats:
            train = [v for v in heats if v != h]
            grp = [v for v in train if grid_of[v] == grid_of[h]]
            for gas in ("co2", "co"):
                if task == "H20":
                    H = cfg["labels"]["H_fixed"]
                    info = {"kind": "fixed", "H": H}
                else:
                    H, cinfo = fold_constant(h, gas, windows, cfg)
                    if H is None:
                        manifest.append({"heat": h, "gas": gas, "task": task, "status": "NA",
                                         "reason": cinfo})
                        continue
                    info = {"kind": "q2_constant", **cinfo}
                te = pack([h], feats, labels, gas, H)
                if te is None:
                    manifest.append({"heat": h, "gas": gas, "task": task, "status": "no_rows"})
                    continue
                Xte, yte, _, idx_te = te
                raw_h = raws[h]["co2" if gas == "co2" else "co"]
                V_te, anchor = raw_anchor(raw_h, idx_te)
                Xs_te = np.concatenate([Xte, V_te], axis=1)
                st = sug_pack(labels, raws, feats, train, gas, H)
                prep = fit_prep(st[0], st[2])
                m = fit_model(prep["transform"](st[0]), st[1], st[2], cfg)
                p_over = np.clip(anchor + m.predict(prep["transform"](Xs_te)), 0, None)
                gt = sug_pack(labels, raws, feats, grp, gas, H) if grp else None
                if gt is not None:
                    prep_g = fit_prep(gt[0], gt[2])
                    mg = fit_model(prep_g["transform"](gt[0]), gt[1], gt[2], cfg)
                    p_grp = np.clip(anchor + mg.predict(prep_g["transform"](Xs_te)), 0, None)
                else:
                    p_grp = p_over.copy()
                g = float(cfg["mix"]["gamma"])
                p_mix = np.clip((1 - g) * p_over + g * p_grp, 0, None)
                b = leading_boundary(raw_h)
                t_src = labels[h]["t"][idx_te]
                t_tgt = t_src + H
                base = np.isfinite(yte) & (t_src >= START_S)
                cond = base & (t_tgt >= b)
                np.savez_compressed(out / ("heat%02d_%s_%s.npz" % (h, gas, task)),
                                    t_source=t_src, t_target=t_tgt, y_true=yte,
                                    p_sug_over=p_over, p_sug_group=p_grp, p_sug_mix=p_mix,
                                    anchor=anchor, b=b, mask_full=base, mask_cond=cond,
                                    H=H, grid=np.array([grid_of[h]]))
                manifest.append({"heat": h, "gas": gas, "task": task, "status": "ok",
                                 "H": H, "n": int(base.sum()), "n_cond": int(cond.sum()),
                                 "b": b, "info": info})
            print("折 %d %s 完成 %.0fs" % (h, task, time.time() - t0))
    (out / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    print("->", out)


if __name__ == "__main__":
    main()
