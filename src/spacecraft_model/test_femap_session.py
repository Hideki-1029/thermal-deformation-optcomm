"""Which open Femap model a case run is allowed to use."""

from __future__ import annotations

import unittest
from pathlib import Path

from src.spacecraft_model.femap.import_structural import classify_open_modfem


class ClassifyOpenModfemTests(unittest.TestCase):
    def setUp(self) -> None:
        self.modfem = Path(__file__).resolve()

    def test_full_path_matches(self) -> None:
        self.assertEqual(
            classify_open_modfem(str(self.modfem), "", self.modfem),
            "match",
        )

    def test_same_filename_in_another_folder_is_other(self) -> None:
        other = self.modfem.parent.parent / self.modfem.name
        self.assertEqual(classify_open_modfem(str(other), "", self.modfem), "other")

    def test_filename_only_matches_when_the_command_line_has_the_path(self) -> None:
        self.assertEqual(
            classify_open_modfem(self.modfem.name, f'femap.exe "{self.modfem}"', self.modfem),
            "match",
        )

    def test_filename_only_without_a_path_is_unknown(self) -> None:
        self.assertEqual(classify_open_modfem(self.modfem.name, "femap.exe", self.modfem), "unknown")
