# -*- coding: utf-8 -*-
"""Q3 因果与数值检查（C5）：带积分解析、无效段缺失、未来扰动不变性。"""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import q3_features as F  # noqa: E402
import q3_io as IO  # noqa: E402

PROJECT_ROOT = Path(__file__).resolve().parents[1]


def check_band():
    wav = np.linspace(0.0, 10.0, 11)
    M1, E, widths = F.band_matrices(wav, 0.0, 10.0, 4)
    I = np.full((1, len(wav)), 5.0)
    Vc = np.ones_like(I, dtype=bool)
    bands = F.band_values(I, Vc, M1, E, widths)
    ok_const = bool(np.allclose(bands, 5.0))
    Vc2 = Vc.copy(); Vc2[0, 3] = False
    bands2 = F.band_values(I, Vc2, M1, E, widths)
    ok_gap = bool(np.isnan(bands2[0, 0]) and np.allclose(bands2[0, 3], 5.0))
    return [{"check": "band_integral_constant", "pass": ok_const, "value": bands.tolist()},
            {"check": "band_gap_missing", "pass": ok_gap, "value": bands2.tolist()}]


def check_future(cfg, heat=1, k=300):
    wav, t, I = IO.read_spectra(heat)
    raw = IO.read_raw_gas(heat)
    lam_l, lam_r = cfg["data"]["common_band_nm"]
    M1, E, widths = F.band_matrices(wav, lam_l, lam_r, int(cfg["data"]["n_bands"]))
    n = min(len(t), 400)
    I = I[:n]; Y = raw["Y"][:n]; t = t[:n]
    Vc, _ = F.causal_mask(I, cfg)
    bands = F.band_values(I, Vc, M1, E, widths)
    X, _ = F.features(bands, t, Y, cfg)

    I2 = I.copy(); I2[k + 1:] = I2[k + 1:] * 1.5 + 500.0
    Vc2, _ = F.causal_mask(I2, cfg)
    bands2 = F.band_values(I2, Vc2, M1, E, widths)
    X2, _ = F.features(bands2, t, Y, cfg)
    same_spec = bool(np.allclose(X[:k + 1], X2[:k + 1], rtol=0, atol=0, equal_nan=True))

    Y2 = Y.copy(); Y2[k + 1:] = Y2[k + 1:] + 5000.0
    X3, _ = F.features(bands, t, Y2, cfg)
    same_oxy = bool(np.allclose(X[:k + 1], X3[:k + 1], rtol=0, atol=0, equal_nan=True))
    return [{"check": "future_spectrum_no_leak", "pass": same_spec, "k": k},
            {"check": "future_oxygen_no_leak", "pass": same_oxy, "k": k}]


def main():
    cfg = IO.load_config()
    checks = check_band() + check_future(cfg)
    for c in checks:
        print("[%s] %-28s %s" % ("PASS" if c["pass"] else "FAIL", c["check"],
                                 {k: v for k, v in c.items() if k not in ("check", "pass")}))
    out = PROJECT_ROOT / "results/q3/cache/causal_checks.json"
    import json
    out.write_text(json.dumps(checks, ensure_ascii=False, indent=2), encoding="utf-8")
    print("all pass:", all(c["pass"] for c in checks))


if __name__ == "__main__":
    main()
