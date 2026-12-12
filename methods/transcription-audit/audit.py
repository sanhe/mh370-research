"""Compare a private three-column transcription with ATSB Table 2 in printed order."""

import argparse
import csv
import hashlib
import io
import re
import sys
from collections import Counter
from difflib import SequenceMatcher
from pathlib import Path

REFERENCE = Path(__file__).resolve().parents[2] / "datasets/atsb-bto-2014.csv"
SHA256 = "f850dd940334d913205d10c123288e5e1d86ae012c7c28906c3c27226f705062"
COLUMNS = ["utc", "bto_us", "transmission_delay_us"]
Row = tuple[str, int, int]


def parse(raw: bytes) -> list[Row]:
    reader = csv.reader(io.StringIO(raw.decode("ascii"), newline=""), strict=True)
    if next(reader, None) != COLUMNS:
        raise ValueError("Expected the three-column CSV header.")
    rows = []
    for index, fields in enumerate(reader, 1):
        if len(fields) != 3:
            raise ValueError(f"Expected three fields in row {index}.")
        utc, bto, delay = fields
        if not re.fullmatch(r"(?:[01]\d|2[0-3]):[0-5]\d:[0-5]\d", utc):
            raise ValueError(f"Invalid UTC time in row {index}.")
        if not (bto.isdecimal() and delay.isdecimal()):
            raise ValueError(f"Expected whole microseconds in row {index}.")
        rows.append((utc, int(bto), int(delay)))
    return rows


def differences(reference: list[Row], transcription: list[Row]) -> list[str]:
    """Report one-based data positions without disclosing any input values."""
    if len(reference) == len(transcription):
        reordered = Counter(reference) == Counter(transcription)
        messages = []
        for i, (left, right) in enumerate(zip(reference, transcription, strict=True), 1):
            if left == right:
                continue
            if reordered:
                messages.append(f"Row {i} out of order")
            else:
                fields = [name for name, a, b in zip(COLUMNS, left, right, strict=True) if a != b]
                messages.append(f"Row {i} differs in {', '.join(fields)}")
        return messages

    # Align whole messages so a single gap does not shift every later comparison.
    messages = []
    alignment = SequenceMatcher(None, reference, transcription, autojunk=False)
    for tag, a, b, c, d in alignment.get_opcodes():
        if tag != "equal":
            messages.extend(f"Missing reference row {i + 1}" for i in range(a, b))
            messages.extend(f"Extra transcription row {i + 1}" for i in range(c, d))
    return messages


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("transcription", type=Path)
    args = parser.parse_args()
    try:
        reference = REFERENCE.read_bytes()
        if hashlib.sha256(reference).hexdigest() != SHA256:
            parser.error("Reference CSV failed its SHA-256 check.")
        expected = parse(reference)
        supplied = parse(args.transcription.read_bytes())
    except (OSError, UnicodeError, csv.Error):
        parser.error("Cannot read an ASCII CSV. Check file access and CSV quoting.")
    except ValueError as error:
        parser.error(str(error))
    print(f"Reference rows {len(expected)}, transcription rows {len(supplied)}")
    changes = differences(expected, supplied)
    if not changes:
        print("All three columns match in printed order.")
    for message in changes:
        print(message)
    return int(bool(changes))


if __name__ == "__main__":
    sys.exit(main())
