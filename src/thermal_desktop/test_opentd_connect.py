"""Connection choice for an open or closed Thermal Desktop drawing."""

from __future__ import annotations

import unittest
from pathlib import Path

from src.thermal_desktop.opentd_runtime import (
    ThermalDesktopConnectionError,
    choose_td_connection,
    open_td_server_command,
)


class OpenTdServerCommandTests(unittest.TestCase):
    def test_versioned_assembly(self) -> None:
        self.assertEqual(open_td_server_command("OpenTDv241"), "RCOPENTDV241DWG")

    def test_unversioned_assembly_is_rejected(self) -> None:
        with self.assertRaises(ValueError):
            open_td_server_command("OpenTD")


class ChooseTdConnectionTests(unittest.TestCase):
    def setUp(self) -> None:
        self.directory = Path(__file__).resolve().parent
        self.target = self.directory / "test_opentd_connect.py"
        self.other = self.directory / "test_case_selection.py"

    def test_open_target_attaches(self) -> None:
        action = choose_td_connection(
            target=self.target,
            open_drawings=[self.target],
            acad_running=True,
            attach_only=True,
            start_new=False,
        )
        self.assertEqual(action, "attach")

    def test_closed_application_opens_the_file(self) -> None:
        action = choose_td_connection(
            target=self.target,
            open_drawings=[],
            acad_running=False,
            attach_only=True,
            start_new=False,
        )
        self.assertEqual(action, "start_file")

    def test_different_open_drawing_is_refused(self) -> None:
        with self.assertRaises(ThermalDesktopConnectionError):
            choose_td_connection(
                target=self.target,
                open_drawings=[self.other],
                acad_running=True,
                attach_only=False,
                start_new=False,
            )

    def test_start_new_is_refused_while_autocad_is_open(self) -> None:
        with self.assertRaises(ThermalDesktopConnectionError):
            choose_td_connection(
                target=self.target,
                open_drawings=[],
                acad_running=True,
                attach_only=False,
                start_new=True,
            )
