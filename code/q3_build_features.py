# -*- coding: utf-8 -*-
"""构建 Q3 特征缓存：单炉或十炉。"""
import argparse
import json
import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import q3_features as F  # noqa: E402
import q3_io as IO  # noqa: E402

PROJECT_ROOT = Path(__file__).resolve().parents[1]


def build(heat, cfg, out_dir):
    t0 = time.time()
    wav, times, I = IO.read_spectra(heat)
    raw = IO.read_raw_gas(heat)
    Y = raw["Y"]
    lam_l, lam_r = cfg["data"]["common_band_nm"]
    M1, E, widths = F.band_matrices(wav, lam_l, lam_r, int(cfg["data"]["n_bands"]))
    Vc, n_susp = F.causal_mask(I, cfg)
    bands = F.band_values(I, Vc, M1, E, widths)
    X, q = F.features(bands, times, Y, cfg)
    q.update({"heat": heat, "n": int(len(times)), "suspect_points": n_susp,
              "suspect_frac": float(n_susp / Vc.size), "elapsed_s": round(time.time() - t0, 1)})
    np.savez_compressed(out_dir / ("heat%02d_features.npz" % heat),
                        X=X.astype(np.float32), t=times, Y=Y, bands=bands,
                        Vc=Vc, quality=json.dumps(q, ensure_ascii=False))
    return q


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--heat", type=int, default=0)
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--output", default="results/q3/cache")
    args = ap.parse_args()
    cfg = IO.load_config()
    out_dir = (PROJECT_ROOT / args.output).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    heats = cfg["split"]["heats"] if args.all else ([args.heat] if args.heat else [1])
    rows = []
    for h in heats:
        q = build(h, cfg, out_dir)
        rows.append(q)
        print("附件%2d: n=%4d 带有效率 %.4f 完整帧 %.4f 疑似 %d (%.5f) 用时 %.1fs" % (
            h, q["n"], q["band_valid_frac"], q["full_band_frac"], q["suspect_points"],
            q["suspect_frac"], q["elapsed_s"]))
    (out_dir / "build_audit.json").write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8")
    print("->", out_dir)


if __name__ == "__main__":
    main()
