"""Compare two treatments of missing depths on an invented planar grid."""

from math import atan, degrees, hypot

Grid = list[list[float | None]]
DX_M, DY_M = 10.0, 20.0
EXPECTED_DEG = degrees(atan(0.20))
TOLERANCE_DEG = 1e-10
GAP_COLUMNS = (3, 4, 5)


def plane(offset_m: float = 2500.0) -> Grid:
    """Depth in metres, increasing with both column and row index."""
    return [[offset_m + 0.12 * col * DX_M + 0.16 * row * DY_M for col in range(9)] for row in range(9)]


def remove_strip(grid: Grid) -> Grid:
    return [[None if col in GAP_COLUMNS else z for col, z in enumerate(row)] for row in grid]


def fill_zero(grid: Grid) -> Grid:
    """Deliberately treat every missing depth as a measurement of 0 m."""
    return [[0.0 if z is None else z for z in row] for row in grid]


def slopes(grid: Grid) -> dict[tuple[int, int], float]:
    """Return angles in degrees for interior cells with all five depths present."""
    result = {}
    for r in range(1, len(grid) - 1):
        for c in range(1, len(grid[r]) - 1):
            left, right = grid[r][c - 1], grid[r][c + 1]
            above, below = grid[r - 1][c], grid[r + 1][c]
            if grid[r][c] is None or left is None or right is None or above is None or below is None:
                continue
            gx = (right - left) / (2 * DX_M)
            gy = (below - above) / (2 * DY_M)
            result[r, c] = degrees(atan(hypot(gx, gy)))
    return result


def summarize(grid: Grid) -> tuple[int, float]:
    angles = slopes(grid)
    return len(angles), max(abs(angle - EXPECTED_DEG) for angle in angles.values())


if __name__ == "__main__":
    intact = plane()
    masked = remove_strip(intact)
    for label, grid in (("intact", intact), ("masked", masked), ("zero-filled", fill_zero(masked))):
        count, error = summarize(grid)
        print(f"{label:12} estimates={count:2}  max_error_deg={error:.9g}")
