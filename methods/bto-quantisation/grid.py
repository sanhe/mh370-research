"""Check each recorded BTO against an integer grid. Read CSV from standard input."""

import argparse
import csv
import re
import sys
from collections.abc import Iterable
from typing import NamedTuple


class Check(NamedTuple):
    row: int
    utc: str
    remainder_us: int


def check_grid(messages: Iterable[tuple[str, int]], *, origin_us: int, step_us: int) -> list[Check]:
    """Return Euclidean remainders in input order, including repeated messages."""
    if type(step_us) is not int or step_us <= 0 or type(origin_us) is not int:
        raise ValueError("Use an integer origin and a positive integer step in microseconds.")
    result = []
    for row, (utc, bto) in enumerate(messages, 1):
        if type(bto) is not int or not utc.strip():
            raise ValueError(f"Invalid time label or integer BTO in row {row}.")
        result.append(Check(row, utc, (bto - origin_us) % step_us))
    return result


def read_messages(stream: Iterable[str]) -> list[tuple[str, int]]:
    reader = csv.reader(stream, strict=True)
    header = next(reader, [])
    if header.count("utc") != 1 or header.count("bto_us") != 1:
        raise ValueError("Expected one utc and one bto_us column.")
    time, value = header.index("utc"), header.index("bto_us")
    messages = []
    for row, fields in enumerate(reader, 1):
        if len(fields) != len(header) or not re.fullmatch(r"[+-]?[0-9]+", fields[value]):
            raise ValueError(f"Invalid field count or noninteger BTO in row {row}.")
        messages.append((fields[time], int(fields[value])))
    if not messages:
        raise ValueError("No message rows.")
    return messages


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--origin-us", type=int, required=True)
    parser.add_argument("--step-us", type=int, required=True)
    args = parser.parse_args()
    try:
        checks = check_grid(read_messages(sys.stdin), origin_us=args.origin_us, step_us=args.step_us)
    except (ValueError, csv.Error) as exc:
        parser.error(str(exc))
    # Row numbers identify messages without echoing user-supplied CSV fields.
    writer = csv.writer(sys.stdout, lineterminator="\n")
    writer.writerow(["row", "remainder_us"])
    writer.writerows((item.row, item.remainder_us) for item in checks)


if __name__ == "__main__":
    main()
