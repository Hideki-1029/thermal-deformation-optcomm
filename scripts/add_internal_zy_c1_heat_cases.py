"""Add internal_zy_c1 heat cases 27-53 to cases/case_matrix.xlsx.

Existing case numbers are left as they are. The five component columns are
IS_COMPO flags: 0 zeros that heat load and leaves the solid in the model.
MY-sun rows set PY to Black. PY-sun rows keep MY at Black.
"""

from __future__ import annotations

from pathlib import Path

import openpyxl

REPO = Path(__file__).resolve().parents[1]
MATRIX = REPO / "cases" / "case_matrix.xlsx"
SHEET = "case_matrix"
COMPO_COLUMNS = ("compo_bat", "compo_obc", "compo_tx", "compo_rw", "compo_gyro")

ALL = (1, 1, 1, 1, 1)
OFF = (0, 0, 0, 0, 0)
BAT = (1, 0, 0, 0, 0)
OBC = (0, 1, 0, 0, 0)
TX = (0, 0, 1, 0, 0)
RW = (0, 0, 0, 1, 0)
GYRO = (0, 0, 0, 0, 1)
BAT_TX_RW = (1, 0, 1, 1, 0)
NO_BAT = (0, 1, 1, 1, 1)
NO_OBC = (1, 0, 1, 1, 1)
NO_TX = (1, 1, 0, 1, 1)
NO_RW = (1, 1, 1, 0, 1)
NO_GYRO = (1, 1, 1, 1, 0)

# number, sun face, power_mode, five flags, case_id tag, note
CASES = (
    (27, "MY", "ALL_HEAT", ALL, "", "MY直射、反対面Black、追加5機器ON。Case 08のMY側"),
    (28, "MY", "STTLCT_PCDU_HEAT", ALL, "", "MY直射、反対面Black、PCDUのみ。Case 19のMY側"),
    (29, "MY", "STTLCT_PROP_HEAT", ALL, "", "MY直射、反対面Black、PROPのみ。Case 18のMY側"),
    (30, "MY", "STTLCT_HEAT", ALL, "", "MY直射、反対面Black、PROPとPCDUがOFF。Case 16のMY側"),
    (31, "PY", "ALL_HEAT", OFF, "COMPO_OFF", "PY直射、追加5機器OFF"),
    (32, "MY", "ALL_HEAT", OFF, "COMPO_OFF", "MY直射、反対面Black、追加5機器OFF"),
    (33, "PY", "ALL_HEAT", BAT, "COMPO_BAT", "PY直射、追加機器はBATのみ"),
    (34, "MY", "ALL_HEAT", BAT, "COMPO_BAT", "MY直射、反対面Black、追加機器はBATのみ"),
    (35, "PY", "ALL_HEAT", OBC, "COMPO_OBC", "PY直射、追加機器はOBCのみ"),
    (36, "MY", "ALL_HEAT", OBC, "COMPO_OBC", "MY直射、反対面Black、追加機器はOBCのみ"),
    (37, "PY", "ALL_HEAT", TX, "COMPO_TX", "PY直射、追加機器はTXのみ"),
    (38, "MY", "ALL_HEAT", TX, "COMPO_TX", "MY直射、反対面Black、追加機器はTXのみ"),
    (39, "PY", "ALL_HEAT", RW, "COMPO_RW", "PY直射、追加機器はRWのみ"),
    (40, "MY", "ALL_HEAT", RW, "COMPO_RW", "MY直射、反対面Black、追加機器はRWのみ"),
    (41, "PY", "ALL_HEAT", GYRO, "COMPO_GYRO", "PY直射、追加機器はGYROのみ"),
    (42, "MY", "ALL_HEAT", GYRO, "COMPO_GYRO", "MY直射、反対面Black、追加機器はGYROのみ"),
    (53, "PY", "ALL_HEAT", BAT_TX_RW, "COMPO_BAT_TX_RW", "PY直射、BAT・TX・RWのみ。係数推定から外す"),
    (43, "PY", "ALL_HEAT", NO_BAT, "COMPO_NO_BAT", "PY直射、BAT以外の追加機器ON"),
    (44, "MY", "ALL_HEAT", NO_BAT, "COMPO_NO_BAT", "MY直射、反対面Black、BAT以外の追加機器ON"),
    (45, "PY", "ALL_HEAT", NO_OBC, "COMPO_NO_OBC", "PY直射、OBC以外の追加機器ON"),
    (46, "MY", "ALL_HEAT", NO_OBC, "COMPO_NO_OBC", "MY直射、反対面Black、OBC以外の追加機器ON"),
    (47, "PY", "ALL_HEAT", NO_TX, "COMPO_NO_TX", "PY直射、TX以外の追加機器ON"),
    (48, "MY", "ALL_HEAT", NO_TX, "COMPO_NO_TX", "MY直射、反対面Black、TX以外の追加機器ON"),
    (49, "PY", "ALL_HEAT", NO_RW, "COMPO_NO_RW", "PY直射、RW以外の追加機器ON"),
    (50, "MY", "ALL_HEAT", NO_RW, "COMPO_NO_RW", "MY直射、反対面Black、RW以外の追加機器ON"),
    (51, "PY", "ALL_HEAT", NO_GYRO, "COMPO_NO_GYRO", "PY直射、GYRO以外の追加機器ON"),
    (52, "MY", "ALL_HEAT", NO_GYRO, "COMPO_NO_GYRO", "MY直射、反対面Black、GYRO以外の追加機器ON"),
)


def case_id(number: int, sun: str, power: str, tag: str) -> str:
    extra = "_PY_Black" if sun == "MY" else ""
    if tag:
        extra += f"_{tag}"
    return f"{number:02d}_LTAN06_800km_1213COLD_{sun}_{power}_{sun}_0p5{extra}"


def case_number(value: object) -> int | None:
    text = str(value or "").strip()
    head = text.split("_", 1)[0]
    if not head.isdigit():
        return None
    return int(head)


def row_values(number: int, sun: str, power: str, flags: tuple[int, ...], tag: str, note: str) -> dict[str, object]:
    opposite = "PY" if sun == "MY" else "MY"
    optics = {face: "alodine1000" for face in ("MX", "MY", "MZ", "PX", "PY", "PZ")}
    optics[sun] = "0p5"
    optics[opposite] = "Black"
    values: dict[str, object] = {
        "case_id": case_id(number, sun, power, tag),
        "case_group": "sensitivity",
        "use_for_model": "exclude",
        "spacecraft_model": "internal_zy_c1",
        "orbit_case": f"LTAN06_800km_1213COLD_{sun}_SUN",
        "beta_angle_deg": -58.26,
        "sun_direction_body": sun,
        "duration_s": 18157.3,
        "sample_interval_s": 60.5,
        "power_mode": power,
        "lct_heat_w": 10,
        "stt_heat_w": 1.5,
        "prop_heat_w": 25,
        "pcdu_heat_w": 10,
        "lct_location": "MZ_center",
        "stt_location": "PZ_center",
        "pcdu_location": "MY_PZside",
        "prop_location": "PY_MZside",
        "constraint_set": "4..thermal_def_fix_mini_close_STT_all_time",
        "notes": note,
    }
    for face, optical in optics.items():
        values[f"Opt_{face}"] = optical
    for column, flag in zip(COMPO_COLUMNS, flags):
        values[column] = flag
    return values


def main() -> None:
    workbook = openpyxl.load_workbook(MATRIX)
    sheet = workbook[SHEET]
    headers = [cell.value for cell in sheet[1]]
    for name in COMPO_COLUMNS:
        if name not in headers:
            headers.append(name)
            sheet.cell(1, len(headers), name)
    index = {str(name): column for column, name in enumerate(headers, start=1) if name}
    present = {
        case_number(sheet.cell(row, index["case_id"]).value)
        for row in range(2, sheet.max_row + 1)
    }
    added = 0
    for spec in CASES:
        number = spec[0]
        if number in present:
            print(f"skip {number}")
            continue
        values = row_values(*spec)
        target = sheet.max_row + 1
        for name, value in values.items():
            if name not in index:
                raise KeyError(f"case matrix has no column {name}")
            sheet.cell(target, index[name], value)
        print(values["case_id"])
        added += 1
    workbook.save(MATRIX)
    print(f"added {added}")


if __name__ == "__main__":
    main()
