"""Offline synthetic checks for the transcription-audit method. No real transcription is stored."""

import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "methods/transcription-audit/audit.py"
spec = importlib.util.spec_from_file_location("transcription_audit", SCRIPT)
assert spec is not None and spec.loader is not None
audit = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = audit
spec.loader.exec_module(audit)

# Invented values for testing only. Rows 2-3 share a second with different values; rows 4-5 are
# identical messages in the same second.
SYNTHETIC = """utc,bto_us,transmission_delay_us
10:00:01,100,1000
10:00:02,120,1000
10:00:02,140,1000
10:00:05,120,1010
10:00:05,120,1010
10:00:09,160,1020
"""


def rows(text: str = SYNTHETIC) -> list:
    return audit.parse(text.encode(), "synthetic")


def without(index: int) -> list:
    table = rows()
    return table[:index] + table[index + 1 :]


class AlignmentTests(unittest.TestCase):
    def test_identical_tables(self) -> None:
        report = audit.compare(rows(), rows())
        self.assertTrue(report["identical"])
        self.assertTrue(report["same_rows_any_order"])
        self.assertEqual(report["differences"], [])
        self.assertEqual(report["rows_per_second_differ"], [])

    def test_missing_second_message_in_a_repeated_second(self) -> None:
        report = audit.compare(rows(), without(2))
        self.assertFalse(report["identical"])
        self.assertEqual(
            report["differences"],
            [
                {
                    "type": "missing",
                    "reference_row": 3,
                    "utc": "10:00:02",
                    "bto_us": 140,
                    "transmission_delay_us": 1000,
                }
            ],
        )
        self.assertEqual(
            report["rows_per_second_differ"],
            [{"utc": "10:00:02", "reference": 2, "transcription": 1}],
        )

    def test_missing_first_message_in_a_repeated_second(self) -> None:
        report = audit.compare(rows(), without(1))
        self.assertEqual(
            [(d["type"], d["reference_row"]) for d in report["differences"]], [("missing", 2)]
        )
        self.assertEqual(report["differences"][0]["bto_us"], 120)

    def test_missing_one_of_two_identical_messages(self) -> None:
        report = audit.compare(rows(), without(4))
        self.assertEqual(len(report["differences"]), 1)
        gone = report["differences"][0]
        self.assertEqual(gone["type"], "missing")
        # Either identical row could be the dropped one; the tool reports the first stably.
        self.assertIn(gone["reference_row"], {4, 5})
        self.assertEqual(
            report["rows_per_second_differ"],
            [{"utc": "10:00:05", "reference": 2, "transcription": 1}],
        )

    def test_comparison_keyed_by_time_would_miss_the_dropped_messages(self) -> None:
        # Counterexample: a dictionary keyed by UTC second keeps one row per second, so it sees
        # no difference when either repeated-second message is dropped.
        def keyed(table: list) -> dict:
            return {row.utc: row for row in table}

        for index in (1, 3):
            with self.subTest(dropped_row=index + 1):
                self.assertEqual(keyed(rows()), keyed(without(index)))
                self.assertFalse(audit.compare(rows(), without(index))["identical"])

    def test_changed_delay(self) -> None:
        table = rows()
        table[3] = audit.Row("10:00:05", 120, 1011)
        report = audit.compare(rows(), table)
        self.assertEqual(
            report["differences"],
            [
                {
                    "type": "changed",
                    "reference_row": 4,
                    "transcription_row": 4,
                    "fields": {"transmission_delay_us": {"reference": 1010, "transcription": 1011}},
                    "same_values_as_reference_rows": [],
                }
            ],
        )
        self.assertFalse(report["same_rows_any_order"])
        self.assertEqual(report["rows_per_second_differ"], [])

    def test_changed_time_moves_a_message_between_seconds(self) -> None:
        table = rows()
        table[2] = audit.Row("10:00:03", 140, 1000)
        report = audit.compare(rows(), table)
        self.assertEqual(
            report["differences"][0]["fields"],
            {"utc": {"reference": "10:00:02", "transcription": "10:00:03"}},
        )
        self.assertEqual(
            report["rows_per_second_differ"],
            [
                {"utc": "10:00:02", "reference": 2, "transcription": 1},
                {"utc": "10:00:03", "reference": 0, "transcription": 1},
            ],
        )

    def test_extra_row(self) -> None:
        table = rows()
        table.insert(3, audit.Row("10:00:03", 130, 1000))
        report = audit.compare(rows(), table)
        self.assertEqual(
            [(d["type"], d.get("transcription_row")) for d in report["differences"]], [("extra", 4)]
        )

    def test_swapped_messages_in_the_same_second(self) -> None:
        table = rows()
        table[1], table[2] = table[2], table[1]
        report = audit.compare(rows(), table)
        self.assertFalse(report["identical"])
        self.assertTrue(report["same_rows_any_order"])
        self.assertEqual(
            [
                (d["type"], d["reference_row"], d["same_values_as_reference_rows"])
                for d in report["differences"]
            ],
            [("changed", 2, [3]), ("changed", 3, [2])],
        )
        self.assertEqual(report["out_of_time_order"], [])
        self.assertEqual(report["rows_per_second_differ"], [])

    def test_row_moved_out_of_time_order(self) -> None:
        table = rows()
        table.insert(0, table.pop())
        report = audit.compare(rows(), table)
        self.assertTrue(report["same_rows_any_order"])
        self.assertEqual(
            [(d["type"], d["reference_row"], d["transcription_row"]) for d in report["differences"]],
            [("moved", 6, 1)],
        )
        self.assertEqual(report["out_of_time_order"], [2])

    def test_independent_errors_are_all_reported(self) -> None:
        table = without(2)
        table[0] = audit.Row("10:00:01", 100, 1001)
        table.append(audit.Row("10:00:10", 170, 1020))
        report = audit.compare(rows(), table)
        self.assertEqual(
            sorted(d["type"] for d in report["differences"]), ["changed", "extra", "missing"]
        )


class ParseTests(unittest.TestCase):
    def assert_rejected(self, text: str, message: str) -> None:
        with self.assertRaises(audit.InputError) as caught:
            audit.parse(text.encode(), "synthetic")
        self.assertIn(message, str(caught.exception))

    def test_rejects_malformed_tables(self) -> None:
        cases = {
            "wrong header": ("time,bto_us,transmission_delay_us\n10:00:01,1,2\n", "header"),
            "short row": ("utc,bto_us,transmission_delay_us\n10:00:01,1\n", "line 2: expected 3"),
            "decimal": ("utc,bto_us,transmission_delay_us\n10:00:01,1.5,2\n", "bto_us"),
            "bad time": ("utc,bto_us,transmission_delay_us\n10:0:01,1,2\n", "HH:MM:SS"),
            "non-ASCII digit": ("utc,bto_us,transmission_delay_us\n10:00:01,1,２\n", "delay"),
            "inner blank": (
                "utc,bto_us,transmission_delay_us\n10:00:01,1,2\n\n10:00:02,1,2\n",
                "line 3: blank row",
            ),
            "no rows": ("utc,bto_us,transmission_delay_us\n", "no data rows"),
            "empty": ("", "missing header"),
        }
        for name, (text, message) in cases.items():
            with self.subTest(name):
                self.assert_rejected(text, message)

    def test_accepts_spreadsheet_exports(self) -> None:
        text = "﻿utc, bto_us ,transmission_delay_us\r\n10:00:01, -5 ,+1000\r\n\r\n"
        self.assertEqual(audit.parse(text.encode(), "synthetic"), [audit.Row("10:00:01", -5, 1000)])

    def test_rejects_oversized_input(self) -> None:
        with self.assertRaises(audit.InputError):
            audit.parse(b"x" * (audit.MAX_BYTES + 1))


class BundledReferenceTests(unittest.TestCase):
    def test_pinned_table_keeps_repeated_seconds(self) -> None:
        reference, info = audit.load_reference(None)
        self.assertTrue(info["pinned"])
        self.assertEqual(len(reference), 17)
        times = [row.utc for row in reference]
        self.assertEqual(times.count("16:00:18"), 2)
        self.assertEqual(times.count("16:00:23"), 2)
        self.assertEqual(audit.compare(reference, reference)["differences"], [])

    def test_detects_a_synthetic_drop_from_the_pinned_table(self) -> None:
        reference, _ = audit.load_reference(None)
        report = audit.compare(reference, reference[:3] + reference[4:])
        self.assertEqual(
            [(d["type"], d["reference_row"], d["utc"]) for d in report["differences"]],
            [("missing", 4, "16:00:18")],
        )


class CommandTests(unittest.TestCase):
    def run_tool(self, *args: str, data: bytes = b"") -> subprocess.CompletedProcess[bytes]:
        return subprocess.run(
            [sys.executable, "-I", "-S", str(SCRIPT), *args],
            input=data,
            capture_output=True,
            cwd=ROOT,
            env={},
            timeout=10,
            check=False,
        )

    def test_exit_status_and_json_report(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            ref = Path(tmp, "reference.csv")
            new = Path(tmp, "transcription.csv")
            ref.write_text(SYNTHETIC)
            new.write_text(SYNTHETIC.replace("10:00:05,120,1010\n", "", 1))
            done = self.run_tool(str(new), "--reference", str(ref), "--json")
            self.assertEqual(done.returncode, 1, done.stderr)
            report = json.loads(done.stdout)
            self.assertFalse(report["reference"]["pinned"])
            self.assertEqual(report["differences"][0]["type"], "missing")
            self.assertNotIn(tmp, done.stdout.decode())

            same = self.run_tool(str(ref), "--reference", str(ref))
            self.assertEqual(same.returncode, 0, same.stderr)
            self.assertIn(b"identical rows in identical order", same.stdout)

            new.write_text("utc,bto_us\n")
            bad = self.run_tool(str(new), "--reference", str(ref))
            self.assertEqual(bad.returncode, 2)
            self.assertIn(b"Transcription audit stopped", bad.stderr)

    def test_default_reference_from_standard_input(self) -> None:
        bundled = (ROOT / "datasets/atsb-bto-2014.csv").read_bytes()
        done = self.run_tool("-", data=bundled)
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn(b"pinned ATSB table", done.stdout)


if __name__ == "__main__":
    unittest.main()
