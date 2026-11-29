# -*- coding: utf-8 -*-
"""Q2 数据读取：序号、累积氧耗、CO2、CO 四列（十炉显式清单）。"""
import os
from pathlib import Path

import numpy as np
import pyxlsb

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DATA = Path(os.environ.get(
    "APMCM_DATA",
    PROJECT_ROOT.parent / "2026 APMCM Problems" / "2026 APMCM Problem B" / "Data"))
FILES = {
    1: "Attachment 1. Heat No. 6B03205.xlsb",
    2: "Attachment 2. Heat No. 6B03206.xlsb",
    3: "Attachment 3. Heat No. 6B03270.xlsb",
    4: "Attachment 4. Heat No. 6B03271.xlsb",
    5: "Attachment 5. Heat No. 6C02057.xlsb",
    6: "Attachment 6. Heat No. 6C02058.xlsb",
    7: "Attachment 7. Heat No. 6C02059.xlsb",
    8: "Attachment 8. Heat No. 6C02060.xlsb",
    9: "Attachment 9. Heat No. 6C02107.xlsb",
    10: "Attachment 10. Heat No. 6C02108.xlsb",
}
ATT1_SHA = "8c73aaefadb9c8d8c3f83b193d9b4583dcfdfb239446c69b7eacd4120820783c"
COL_SEQ, COL_Y, COL_CO2, COL_CO = 0, 2048, 2049, 2050


def read_tail(heat: int) -> dict:
    """读取一炉的序号、累积氧耗、CO2、CO 与表头。"""
    name = FILES[heat]
    header = None
    seq, y, co2, co = [], [], [], []
    sheet_name = None
    with pyxlsb.open_workbook(str(DATA / name)) as wb:
        with wb.get_sheet(1) as sh:
            sheet_name = sh.name
            for i, row in enumerate(sh):
                if i == 0:
                    header = [c.v for c in row]
                    continue
                seq.append(row[COL_SEQ].v)
                y.append(row[COL_Y].v)
                co2.append(row[COL_CO2].v)
                co.append(row[COL_CO].v)
    return {"heat": heat, "file": name, "sheet": sheet_name, "header": header,
            "seq": np.asarray(seq), "Y": np.asarray(y, dtype=float),
            "co2": np.asarray(co2, dtype=float), "co": np.asarray(co, dtype=float)}
