"""Run TD, Femap, and LOS for one spacecraft model and a list of cases.

The command prints the open Thermal Desktop drawing, the open Femap file,
and free space on their drives. It starts only after both prompts are
answered y or yes, and only when each drive has room for two case outputs.
A different drawing is not opened, and a second Femap is not started.

    python scripts/run_case_batch.py runs/internal_zy_c1_heat.yaml

A case whose LOS csv already has 301 rows is skipped. After a new LOS csv
is written, that case's Nastran op2 and deck are deleted. Temperatures and
the LOS csv are kept.
"""

from __future__ import annotations

import re
import shutil
import subprocess
import sys
from pathlib import Path

import pandas as pd
import yaml

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

from src.spacecraft_model.femap.import_structural import _process_command_lines  # noqa: E402
from src.spacecraft_model.spec import load_spec  # noqa: E402
from src.thermal_desktop.case_selection import case_number_from_name  # noqa: E402
from src.thermal_desktop.opentd_runtime import (  # noqa: E402
    _open_drawing_paths,
    autocad_process_running,
    same_drawing,
)

LOS_ROWS = 301
COMMAND_TOKEN = re.compile(r'"([^"]+)"|(\S+)')
GIB = 1024**3
# Measured decks are about 4.7 GiB. Keep a margin above that.
DEFAULT_PEAK = 6 * GIB
FLOOR_MIN = 12 * GIB


def peak_bytes(structural_dir: Path | None) -> int:
    largest = 0
    if structural_dir is not None and structural_dir.is_dir():
        for case_dir in structural_dir.iterdir():
            if not case_dir.is_dir():
                continue
            for path in case_dir.iterdir():
                if path.is_file() and path.suffix.casefold() == ".op2":
                    largest = max(largest, path.stat().st_size)
    if largest == 0:
        return DEFAULT_PEAK
    return largest + int(0.4 * GIB)


def floor_bytes(peak: int) -> int:
    return max(FLOOR_MIN, peak * 2)


def report_space(paths: list[Path], peak: int, log_path: Path, *, explain: bool) -> bool:
    floor = floor_bytes(peak)
    seen: list[str] = []
    ok = True
    for path in paths:
        anchor = Path(path).anchor
        if not anchor or anchor in seen:
            continue
        seen.append(anchor)
        free = shutil.disk_usage(anchor).free
        if explain:
            line = (
                f"{anchor} 空き {free / GIB:.1f} GiB。"
                f"1ケースの途中で約 {peak / GIB:.1f} GiB 使い、"
                f"LOS のあと op2 とデッキを消します。"
                f"空きが {floor / GIB:.0f} GiB 未満なら止めます。"
            )
        else:
            line = f"{anchor} 空き {free / GIB:.1f} GiB"
        print(line, flush=True)
        with log_path.open("a", encoding="utf-8") as log:
            log.write(line + "\n")
        if free < floor:
            ok = False
    return ok


def confirm(prompt: str) -> bool:
    answer = input(prompt).strip().casefold()
    return answer in {"y", "yes"}


def open_drawings() -> list[Path]:
    if not autocad_process_running():
        return []
    return _open_drawing_paths()


def open_modfems() -> list[Path]:
    found: list[Path] = []
    for command in _process_command_lines("femap.exe").values():
        for quoted, bare in COMMAND_TOKEN.findall(command):
            token = quoted or bare
            if token.casefold().endswith(".modfem"):
                path = Path(token)
                if path not in found:
                    found.append(path)
    return found


def load_cases(numbers: list[int]) -> list[tuple[int, str]]:
    frame = pd.read_excel(REPO / "cases" / "case_matrix.xlsx", sheet_name="case_matrix")
    by_number: dict[int, str] = {}
    for case_id in frame["case_id"]:
        number = case_number_from_name(str(case_id))
        if number in numbers:
            if number in by_number:
                raise SystemExit(f"case number {number} is in the matrix twice")
            by_number[number] = str(case_id)
    missing = [number for number in numbers if number not in by_number]
    if missing:
        raise SystemExit(f"case matrix is missing {missing}")
    return [(number, by_number[number]) for number in numbers]


def los_rows(path: Path) -> int:
    if not path.is_file():
        return 0
    return len(pd.read_csv(path))


def run_logged(command: list[str], log_path: Path) -> tuple[int, str]:
    print("\n" + " ".join(command), flush=True)
    with log_path.open("a", encoding="utf-8") as log:
        log.write("\n$ " + " ".join(command) + "\n")
        log.flush()
        process = subprocess.Popen(
            command,
            cwd=REPO,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
        )
        assert process.stdout is not None
        lines: list[str] = []
        for line in process.stdout:
            print(line, end="", flush=True)
            log.write(line)
            lines.append(line)
        code = process.wait()
        log.write(f"\nexit {code}\n")
        log.flush()
    return code, "".join(lines)


def delete_bulk(case_dir: Path, log_path: Path) -> None:
    if not case_dir.is_dir():
        return
    removed: list[Path] = []
    for path in case_dir.glob("*"):
        if not path.is_file():
            continue
        if path.suffix.casefold() == ".op2":
            removed.append(path)
        elif path.suffix.casefold() == ".dat" and path.name != "temperatures.dat":
            removed.append(path)
    for path in removed:
        path.unlink()
        print(f"  deleted {path.name}", flush=True)
    with log_path.open("a", encoding="utf-8") as log:
        for path in removed:
            log.write(f"deleted {path}\n")


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if len(args) != 1:
        print("usage: python scripts/run_case_batch.py runs/internal_zy_c1_heat.yaml")
        return 2
    config_path = Path(args[0])
    if not config_path.is_file():
        config_path = REPO / config_path
    config = yaml.safe_load(config_path.read_text(encoding="utf-8"))
    spec_path = REPO / str(config["spec"])
    spec = load_spec(spec_path)
    numbers = [int(number) for number in config["cases"]]
    template = str(config.get("template_case", 8))
    cases = load_cases(numbers)
    log_path = config_path.with_suffix(".log")

    print("対象モデル:", spec.name)
    print("TD 図面:", spec.thermal_dwg)
    print("ケース:")
    for number, case_id in cases:
        print(f"  {number:>3}  {case_id}")
    print("LOS が 301 行あるケースは飛ばします。")
    print("新しい LOS を書いたケースは、op2 と Nastran デッキを消します。温度と CSV は残します。")

    drawings = open_drawings()
    modfems = open_modfems()
    print("\n開いている TD 図面:")
    if drawings:
        for path in drawings:
            print(f"  {path}")
    else:
        print("  なし")
    print("開いている Femap:")
    if modfems:
        for path in modfems:
            print(f"  {path}")
    else:
        print("  なし")

    if len(drawings) != 1 or not same_drawing(drawings[0], spec.thermal_dwg):
        print("\n対象の TD 図面が1つだけ開いているときだけ開始します。")
        print(f"開くファイル: {spec.thermal_dwg}")
        return 2
    if len(modfems) != 1 or not modfems[0].is_file():
        print("\nFemap ファイルが1つだけ開いているときだけ開始します。")
        return 2
    drawing = drawings[0]
    modfem = modfems[0]
    structural_dir = modfem.parent
    peak = peak_bytes(structural_dir)
    if not report_space([drawing, modfem], peak, log_path, explain=True):
        print("空きが足りないので開始しません。")
        return 2

    if not confirm(f"\nこの TD 図面で実行しますか? {drawing}\n[y/N]: "):
        print("開始しません。")
        return 2
    if not confirm(f"この Femap ファイルで実行しますか? {modfem}\n[y/N]: "):
        print("開始しません。")
        return 2

    create = [
        sys.executable,
        "-m",
        "src.thermal_desktop.create_td_cases",
        "--cases",
        ",".join(str(number) for number, _case_id in cases),
        "--template",
        template,
        "--dwg",
        str(spec.thermal_dwg),
        "--attach-only",
        "--skip-existing",
    ]
    code, _text = run_logged(create, log_path)
    if code != 0:
        print("Case Set の作成で止まったので、温度計算には進みません。")
        return code

    failed: list[str] = []
    for number, case_id in cases:
        los_path = REPO / "results" / "femap_deformation" / spec.name / case_id / "los_angles.csv"
        if los_rows(los_path) == LOS_ROWS:
            print(f"\nskip {case_id}: LOS は {LOS_ROWS} 行あります")
            with log_path.open("a", encoding="utf-8") as log:
                log.write(f"\nskip {case_id}: {LOS_ROWS} rows\n")
            continue
        if not report_space([drawing, modfem], peak, log_path, explain=False):
            failed.append(f"{case_id}: disk")
            print("空きが減ったので、残りのケースは始めません。")
            break
        sinda_out = spec.thermal_dwg.parent / "transient" / f"{case_id}.out"
        thermal = [
            sys.executable,
            "-m",
            "src.thermal_desktop.run_td_cases",
            "--spec",
            str(spec_path),
            "--cases",
            str(number),
            "--attach-only",
            "--skip-map",
        ]
        code, _text = run_logged(thermal, log_path)
        if code != 0 or not sinda_out.is_file():
            failed.append(f"{case_id}: TD")
            continue
        femap = [
            sys.executable,
            "-m",
            "src.femap_deformation.run_generated_case",
            "--spec",
            str(spec_path),
            "--case",
            case_id,
            "--sinda-out",
            str(sinda_out),
            "--structural-dir",
            str(structural_dir),
            "--modfem",
            str(modfem),
        ]
        code, text = run_logged(femap, log_path)
        if los_rows(los_path) != LOS_ROWS and "Femap is open on" in text:
            print("Femap の接続を1回やり直します。", flush=True)
            code, text = run_logged(femap, log_path)
        if los_rows(los_path) != LOS_ROWS:
            failed.append(f"{case_id}: LOS exit {code}")
            continue
        delete_bulk(structural_dir / case_id, log_path)
        print(f"done {case_id}", flush=True)

    print("\n完了。ログ:", log_path)
    if failed:
        print("失敗:")
        for line in failed:
            print(f"  {line}")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
