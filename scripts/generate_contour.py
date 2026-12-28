#!/usr/bin/env python3
"""Generate seamless monochrome topographic contour SVGs (dark & light).

Uses marching squares over a smooth multi-peak elevation field to produce real
cartographic isolines — a quiet nod to GIS/DEM modeling with zero visual clutter.
Zero external dependencies.
"""

from __future__ import annotations

import math
from collections import defaultdict
from pathlib import Path

W, H = 1200, 176
NX, NY = 180, 44  # smooth sampling grid


def height(x: float, y: float) -> float:
    """Normalized smooth multi-peak terrain field on [0, 1] x [0, 1]."""
    # Gentle diagonal ridge + 3 distinct peaks + subtle harmonic undulation
    p1 = 1.00 * math.exp(-((x - 0.24) ** 2 / 0.028 + (y - 0.54) ** 2 / 0.16))
    p2 = 0.88 * math.exp(-((x - 0.72) ** 2 / 0.036 + (y - 0.42) ** 2 / 0.18))
    p3 = 0.62 * math.exp(-((x - 0.50) ** 2 / 0.022 + (y - 0.78) ** 2 / 0.14))
    p4 = 0.52 * math.exp(-((x - 0.90) ** 2 / 0.024 + (y - 0.68) ** 2 / 0.15))
    p5 = 0.46 * math.exp(-((x - 0.08) ** 2 / 0.020 + (y - 0.28) ** 2 / 0.14))
    warp = (
        0.045 * math.sin(x * 13.0 + y * 5.0)
        + 0.030 * math.cos(x * 7.5 - y * 9.0)
        + 0.018 * math.sin((x + y) * 19.0)
    )
    return p1 + p2 + p3 + p4 + p5 + warp


def quant(pt: tuple[float, float]) -> tuple[int, int]:
    return (round(pt[0] * 10), round(pt[1] * 10))


def marching_squares(grid: list[list[float]], level: float) -> list[list[tuple[float, float]]]:
    dx = W / NX
    dy = H / NY
    segments: list[tuple[tuple[float, float], tuple[float, float]]] = []

    def interp(x0: float, y0: float, v0: float, x1: float, y1: float, v1: float) -> tuple[float, float]:
        denom = v1 - v0
        t = 0.5 if abs(denom) < 1e-9 else (level - v0) / denom
        t = max(0.0, min(1.0, t))
        return (x0 + t * (x1 - x0), y0 + t * (y1 - y0))

    for j in range(NY):
        y0 = j * dy
        y1 = (j + 1) * dy
        for i in range(NX):
            x0 = i * dx
            x1 = (i + 1) * dx
            tl = grid[j][i]
            tr = grid[j][i + 1]
            br = grid[j + 1][i + 1]
            bl = grid[j + 1][i]

            idx = (
                (8 if tl >= level else 0)
                | (4 if tr >= level else 0)
                | (2 if br >= level else 0)
                | (1 if bl >= level else 0)
            )
            if idx == 0 or idx == 15:
                continue

            top = interp(x0, y0, tl, x1, y0, tr)
            right = interp(x1, y0, tr, x1, y1, br)
            bottom = interp(x0, y1, bl, x1, y1, br)
            left = interp(x0, y0, tl, x0, y1, bl)

            table = {
                1: [(left, bottom)],
                2: [(bottom, right)],
                3: [(left, right)],
                4: [(top, right)],
                5: [(left, top), (bottom, right)],
                6: [(top, bottom)],
                7: [(left, top)],
                8: [(left, top)],
                9: [(top, bottom)],
                10: [(left, bottom), (top, right)],
                11: [(top, right)],
                12: [(left, right)],
                13: [(bottom, right)],
                14: [(left, bottom)],
            }
            for a, b in table[idx]:
                segments.append((a, b))

    # Stitch segments into continuous polylines for clean compact SVG output
    adj: dict[tuple[int, int], list[int]] = defaultdict(list)
    for si, (a, b) in enumerate(segments):
        adj[quant(a)].append(si)
        adj[quant(b)].append(si)

    used = [False] * len(segments)
    polylines: list[list[tuple[float, float]]] = []

    def extend(chain: list[tuple[float, float]], at_end: bool) -> None:
        while True:
            key = quant(chain[-1] if at_end else chain[0])
            nxt_idx = None
            for si in adj[key]:
                if not used[si]:
                    nxt_idx = si
                    break
            if nxt_idx is None:
                break
            used[nxt_idx] = True
            a, b = segments[nxt_idx]
            nxt = b if quant(a) == key else a
            if at_end:
                chain.append(nxt)
            else:
                chain.insert(0, nxt)

    for si, (a, b) in enumerate(segments):
        if used[si]:
            continue
        used[si] = True
        chain = [a, b]
        extend(chain, True)
        extend(chain, False)
        if len(chain) >= 3:
            polylines.append(chain)

    return polylines


def poly_to_path(pts: list[tuple[float, float]]) -> str:
    cmds = [f"M{pts[0][0]:.1f} {pts[0][1]:.1f}"]
    for x, y in pts[1:]:
        cmds.append(f"L{x:.1f} {y:.1f}")
    return "".join(cmds)


def build_svg(grid: list[list[float]], peak: tuple[float, float], ink: str, is_dark: bool) -> str:
    min_v = min(min(row) for row in grid)
    max_v = max(max(row) for row in grid)
    n_levels = 15
    paths: list[str] = []

    for k in range(1, n_levels):
        level = min_v + (max_v - min_v) * (k / n_levels)
        is_index = (k % 3 == 0)
        sw = "1.05" if is_index else "0.6"
        op = (0.34 if is_index else 0.16) if is_dark else (0.28 if is_index else 0.13)
        # Slightly emphasize higher elevations
        if k > n_levels * 0.65:
            op += 0.08
        d_parts = [poly_to_path(pl) for pl in marching_squares(grid, level)]
        if d_parts:
            paths.append(
                f'    <path d="{"".join(d_parts)}" stroke="{ink}" stroke-width="{sw}" stroke-opacity="{op:.2f}"/>'
            )

    px, py = peak
    # Subtle second peak marker
    p2x, p2y = 0.72 * W, 0.42 * H

    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" aria-label="Topographic elevation contour field">
  <defs>
    <linearGradient id="fadeX" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="#fff" stop-opacity="0"/>
      <stop offset="10%" stop-color="#fff" stop-opacity="1"/>
      <stop offset="90%" stop-color="#fff" stop-opacity="1"/>
      <stop offset="100%" stop-color="#fff" stop-opacity="0"/>
    </linearGradient>
    <linearGradient id="fadeY" x1="0%" y1="0%" x2="0%" y2="100%">
      <stop offset="0%" stop-color="#fff" stop-opacity="0.15"/>
      <stop offset="18%" stop-color="#fff" stop-opacity="1"/>
      <stop offset="82%" stop-color="#fff" stop-opacity="1"/>
      <stop offset="100%" stop-color="#fff" stop-opacity="0"/>
    </linearGradient>
    <mask id="edgeMask">
      <rect width="{W}" height="{H}" fill="url(#fadeX)"/>
    </mask>
    <mask id="vertMask">
      <rect width="{W}" height="{H}" fill="url(#fadeY)"/>
    </mask>
  </defs>
  <g mask="url(#edgeMask)">
    <g mask="url(#vertMask)" fill="none" stroke-linecap="round" stroke-linejoin="round">
{chr(10).join(paths)}
      <!-- Subtle cartographic elevation markers -->
      <g stroke="{ink}" stroke-opacity="0.45" stroke-width="0.9">
        <line x1="{px - 6:.1f}" y1="{py:.1f}" x2="{px + 6:.1f}" y2="{py:.1f}"/>
        <line x1="{px:.1f}" y1="{py - 6:.1f}" x2="{px:.1f}" y2="{py + 6:.1f}"/>
        <circle cx="{px:.1f}" cy="{py:.1f}" r="2.2" fill="{ink}" fill-opacity="0.55" stroke="none"/>
        <circle cx="{p2x:.1f}" cy="{p2y:.1f}" r="2.0" fill="none"/>
      </g>
    </g>
  </g>
</svg>
'''


def main() -> None:
    grid = [[height(i / NX, j / NY) for i in range(NX + 1)] for j in range(NY + 1)]
    # Locate actual global peak for marker
    best = (-1e9, 0.0, 0.0)
    for j in range(NY + 1):
        for i in range(NX + 1):
            v = grid[j][i]
            if v > best[0]:
                best = (v, i * W / NX, j * H / NY)
    peak = (best[1], best[2])

    out = Path(__file__).resolve().parent.parent / "assets"
    out.mkdir(parents=True, exist_ok=True)
    (out / "contour-dark.svg").write_text(build_svg(grid, peak, "#e6edf3", is_dark=True), encoding="utf-8", newline="\n")
    (out / "contour-light.svg").write_text(build_svg(grid, peak, "#1f2328", is_dark=False), encoding="utf-8", newline="\n")
    print(f"Generated contour-dark.svg and contour-light.svg (peak at {peak[0]:.1f}, {peak[1]:.1f})")


if __name__ == "__main__":
    main()
