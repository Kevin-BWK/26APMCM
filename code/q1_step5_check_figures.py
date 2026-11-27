# -*- coding: utf-8 -*-
"""第5步图-模型一致性与面片拓扑核对（十炉，B3）。

核对口径：
  * 显示面片是否绘制，由它覆盖的**全部原始单元**是否可用决定（见 q1_step5_deliver.display_grid）；
  * 断言1：每个"四角均有限"的显示面片，其覆盖的原始矩形内不得有不可用格（拓扑不跨洞）；
  * 断言2：饱和格必须落在未绘制面片覆盖的区域内（不会被连面）；
  * 断言3：图中 NaN 结点数应等于"被至少一个未绘制面片包含的结点数"（同源）。
"""
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import q1_io  # noqa: E402
import q1_rules as R  # noqa: E402
from q1_surface import SpectrumSurface  # noqa: E402
from q1_step5_deliver import ALL, display_grid  # noqa: E402

PROJECT_ROOT = Path(__file__).resolve().parents[1]


def main() -> int:
    run = Path(sys.argv[1]) if len(sys.argv) > 1 else (
        PROJECT_ROOT / "results" / "q1" / "run5c_deliver_20261127_153744")
    run = (PROJECT_ROOT / run).resolve() if not run.is_absolute() else run
    out = []
    for heat, fname in ALL.items():
        model = SpectrumSurface.load(run / ("heat%02d_S1_model.npz" % heat))
        d = q1_io.read_heat(fname)
        sat = d["values"] == 65535
        usable = np.isin(model.status, R.USABLE)
        ti, wi, Z, qv = display_grid(model, usable)

        # 断言1：每个四角有限的显示面片，其覆盖矩形内无不可用格
        violations = 0
        drawn = 0
        holes = ~usable
        for k in range(len(ti) - 1):
            for l in range(len(wi) - 1):
                if np.isfinite(Z[k, l]) and np.isfinite(Z[k + 1, l]) \
                        and np.isfinite(Z[k, l + 1]) and np.isfinite(Z[k + 1, l + 1]):
                    drawn += 1
                    if holes[ti[k]:ti[k + 1] + 1, wi[l]:wi[l + 1] + 1].any():
                        violations += 1
        # 断言2：饱和格所在显示区域必须处于未绘制面片覆盖范围
        sat_uncovered = 0
        for i, j in np.argwhere(sat):
            k = int(np.searchsorted(ti, i, side="right") - 1)
            l = int(np.searchsorted(wi, j, side="right") - 1)
            k = min(max(k, 0), len(ti) - 2); l = min(max(l, 0), len(wi) - 2)
            if qv[k, l]:
                sat_uncovered += 1
        # 断言3：NaN 结点来源
        nan_nodes = int((~np.isfinite(Z)).sum())
        bad = ~qv
        nan_from_quads = np.zeros_like(Z, dtype=bool)
        nan_from_quads[:-1, :-1] |= bad; nan_from_quads[1:, :-1] |= bad
        nan_from_quads[:-1, 1:] |= bad; nan_from_quads[1:, 1:] |= bad
        same_src = bool(np.array_equal(~np.isfinite(Z), nan_from_quads))

        ok = (violations == 0 and sat_uncovered == 0 and same_src)
        out.append({"heat": heat, "quads_total": int(qv.size), "quads_drawn": int(drawn),
                    "drawn_quads_spanning_hole": int(violations),
                    "sat_cells_in_drawn_quads": int(sat_uncovered),
                    "nan_nodes": nan_nodes, "nan_source_matches": same_src,
                    "pass": bool(ok)})
        print("附件%2d: 面片 %d/%d | 跨洞 %d | 饱和被连面 %d | NaN %d | 同源 %s"
              % (heat, drawn, qv.size, violations, sat_uncovered, nan_nodes, same_src))

    all_pass = all(o["pass"] for o in out)
    (run / "figure_model_consistency.json").write_text(
        json.dumps({"criteria": ["四角有限的显示面片其覆盖原始矩形无不可用格",
                                 "饱和格不落在已绘面片内",
                                 "NaN 结点集合与未绘面片同源"],
                    "rows": out, "all_pass": all_pass}, ensure_ascii=False, indent=2),
        encoding="utf-8")
    print("\n面片拓扑:", "PASS" if all_pass else "FAIL")
    return 0 if all_pass else 1


if __name__ == "__main__":
    sys.exit(main())
