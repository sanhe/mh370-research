"""Synthetic messages only. The first pair shares a second but differs in BTO."""

import hashlib
import io
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from importlib import import_module
from pathlib import Path
from unittest.mock import patch

audit = import_module("methods.transcription-audit.audit")
HEADER = b"utc,bto_us,transmission_delay_us\n"
FIRST = b"12:01:00,220,1000\n"
SECOND = b"12:01:00,221,1000\n"
LAST = b"12:01:01,222,1001\n"
CSV = HEADER + FIRST + SECOND + LAST


class TranscriptionTests(unittest.TestCase):
    def compare(self, candidate: bytes) -> list[str]:
        messages: list[str] = audit.differences(audit.parse(CSV), audit.parse(candidate))
        return messages

    def test_missing_either_message_at_same_second(self) -> None:
        for number, row in enumerate((FIRST, SECOND, LAST), 1):
            with self.subTest(number=number):
                self.assertEqual(
                    self.compare(CSV.replace(row, b"")), [f"Missing reference row {number}"]
                )

    def test_preserve_order_and_multiplicity(self) -> None:
        self.assertEqual(self.compare(CSV.replace(b"\n", b"\r\n")), [])
        self.assertEqual(
            self.compare(HEADER + SECOND + FIRST + LAST),
            ["Row 1 out of order", "Row 2 out of order"],
        )
        self.assertEqual(self.compare(CSV + LAST), ["Extra transcription row 4"])
        self.assertEqual(self.compare(CSV.replace(FIRST, SECOND)), ["Row 1 differs in bto_us"])

    def test_changed_delay_and_time(self) -> None:
        edited = CSV.replace(b"221,1000", b"221,1002").replace(b"12:01:01", b"12:01:02")
        self.assertEqual(
            self.compare(edited), ["Row 2 differs in transmission_delay_us", "Row 3 differs in utc"]
        )

    def test_reject_malformed_input(self) -> None:
        for raw in (
            b"",
            FIRST,
            CSV + b"\n",
            CSV.replace(b"12:", b"25:"),
            CSV.replace(b"220", b"2.2"),
            CSV.replace(b"221", b"221,1"),
        ):
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                audit.parse(raw)

    def test_cli_status_and_privacy(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            reference = Path(directory) / "reference.csv"
            private = Path(directory) / "private.csv"
            reference.write_bytes(CSV)
            digest = hashlib.sha256(CSV).hexdigest()
            with (
                patch.object(audit, "REFERENCE", reference),
                patch.object(audit, "SHA256", digest),
                patch("sys.argv", ["audit.py", str(private)]),
            ):
                output = io.StringIO()
                with redirect_stdout(output), redirect_stderr(output):
                    private.write_bytes(CSV)
                    self.assertEqual(audit.main(), 0)
                    self.assertIn("match in printed order", output.getvalue())
                    private.write_bytes(CSV.replace(FIRST, b""))
                    self.assertEqual(audit.main(), 1)
                    private.write_bytes(HEADER + b"private text\n")
                    with self.assertRaises(SystemExit) as invalid:
                        audit.main()
                    self.assertEqual(invalid.exception.code, 2)
                    reference.write_bytes(CSV + LAST)
                    with self.assertRaisesRegex(SystemExit, "2"):
                        audit.main()
                self.assertIn("SHA-256", output.getvalue())
                for sensitive in ("private", "12:01", "1000", str(directory)):
                    self.assertNotIn(sensitive, output.getvalue())
