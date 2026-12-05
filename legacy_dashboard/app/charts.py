"""Charts drawn on the server as plain SVG and HTML.

Old browsers can't run Home Assistant's chart library, but iOS 9 and
Android 4.4 show inline SVG fine. The SVGs stretch to the card's width
(preserveAspectRatio="none"), so labels stay in HTML where text can't be
squashed, and lines keep their width with vector-effect.
"""
import html
import math

E = html.escape

# Home Assistant's history colours, roughly.
PALETTE = ["#44739e", "#e6a23c", "#26a69a", "#ab47bc", "#ef5350", "#7e57c2", "#9ccc65", "#29b6f6",
           "#ff7043", "#8d6e63"]
W = 1000  # SVG user units across


def color(i):
    return PALETTE[i % len(PALETTE)]


def fmt_num(v):
    if v is None:
        return "–"
    a = abs(v)
    if a >= 100:
        return "%d" % round(v)
    if a >= 10:
        return ("%.1f" % v).rstrip("0").rstrip(".")
    return ("%.2f" % v).rstrip("0").rstrip(".")


def _scale(lo, hi):
    if lo == hi:
        lo, hi = lo - 1, hi + 1
    pad = (hi - lo) * 0.08
    return lo - pad, hi + pad


def line_chart(series, t0, t1, unit="", height=120, fill=False, labels=True):
    """series: [(colour, [(t, value), ...]), ...] with t in epoch seconds."""
    vals = [v for _, pts in series for _, v in pts]
    if not vals:
        return '<div class="chart empty">No data</div>'
    lo, hi = _scale(min(vals), max(vals))
    span = max(1.0, t1 - t0)
    paths = []
    for col, pts in series:
        if not pts:
            continue
        xy = ["%.1f,%.1f" % ((max(t0, t) - t0) / span * W, height - (v - lo) / (hi - lo) * height) for t, v in pts]
        if fill:
            first_x = xy[0].split(",")[0]
            last_x = xy[-1].split(",")[0]
            paths.append('<polygon points="%s,%d %s %s,%d" fill="%s" fill-opacity=".18" stroke="none"/>' % (
                first_x, height, " ".join(xy), last_x, height, col))
        paths.append('<polyline points="%s" fill="none" stroke="%s" stroke-width="2" stroke-linejoin="round" '
                     'vector-effect="non-scaling-stroke"/>' % (" ".join(xy), col))
    svg = '<svg class="csvg" viewBox="0 0 %d %d" preserveAspectRatio="none" style="height:%dpx">%s</svg>' % (
        W, height, height, "".join(paths))
    if not labels:
        return '<div class="chart">%s</div>' % svg
    u = (" " + E(unit)) if unit else ""
    return ('<div class="chart"><div class="cax"><span>%s%s</span><span>%s%s</span></div>%s</div>') % (
        fmt_num(max(vals)), u, fmt_num(min(vals)), u, svg)


def bar_chart(series, unit="", height=120):
    """series: [(colour, [value or None, ...]), ...]; every series has one value per period."""
    n = max((len(v) for _, v in series), default=0)
    vals = [x for _, v in series for x in v if x is not None]
    if not n or not vals:
        return '<div class="chart empty">No data</div>'
    hi = max(0.0, max(vals))
    lo = min(0.0, min(vals))
    if hi == lo:
        hi = lo + 1
    slot = float(W) / n
    k = len(series)
    bw = slot * 0.8 / k
    rects = []
    zero = height - (0 - lo) / (hi - lo) * height
    for si, (col, v) in enumerate(series):
        for i, x in enumerate(v):
            if x is None:
                continue
            y = height - (x - lo) / (hi - lo) * height
            top, bot = min(y, zero), max(y, zero)
            rects.append('<rect x="%.1f" y="%.1f" width="%.1f" height="%.1f" fill="%s"/>' % (
                i * slot + slot * 0.1 + si * bw, top, bw, max(0.5, bot - top), col))
    svg = '<svg class="csvg" viewBox="0 0 %d %d" preserveAspectRatio="none" style="height:%dpx">%s</svg>' % (
        W, height, height, "".join(rects))
    u = (" " + E(unit)) if unit else ""
    return '<div class="chart"><div class="cax"><span>%s%s</span><span>%s</span></div>%s</div>' % (
        fmt_num(max(vals)), u, fmt_num(lo) + u if lo < 0 else "0", svg)


def timeline(rows, t0, t1):
    """rows: [(name_html, [(start, end, colour, label), ...]), ...] -> HTML bars."""
    span = max(1.0, t1 - t0)
    out = []
    for name, segs in rows:
        bars = []
        for s, e, col, label in segs:
            s, e = max(t0, s), min(t1, e)
            if e <= s:
                continue
            w = (e - s) / span * 100
            bars.append('<span style="width:%.3f%%;background:%s" title="%s">%s</span>' % (
                w, col, E(label), E(label) if w > 12 else ""))
        out.append('<div class="tlrow"><div class="tlname">%s</div><div class="tlbar">%s</div></div>' % (name, "".join(bars)))
    return '<div class="timeline">%s</div>' % "".join(out)


def _arc(p0, p1, r=40, cx=50, cy=50):
    """Arc along the gauge's half circle between fractions p0..p1 (0 = left, 1 = right)."""
    a0, a1 = math.pi * (1 - p0), math.pi * (1 - p1)
    x0, y0 = cx + r * math.cos(a0), cy - r * math.sin(a0)
    x1, y1 = cx + r * math.cos(a1), cy - r * math.sin(a1)
    return "M%.2f %.2f A%d %d 0 0 1 %.2f %.2f" % (x0, y0, r, r, x1, y1)


def gauge(pct, col, segments=None, needle=False):
    """Half-circle gauge like HA's. pct 0..1 (None: no value). segments: [(from_frac, colour), ...]."""
    parts = ['<path d="%s" fill="none" stroke="#2a313a" stroke-width="12"/>' % _arc(0, 1)]
    if needle and segments:
        for i, (f, c) in enumerate(segments):
            to = segments[i + 1][0] if i + 1 < len(segments) else 1.0
            if to > f:
                parts.append('<path d="%s" fill="none" stroke="%s" stroke-width="12"/>' % (_arc(max(0, f), min(1, to)), c))
    elif pct is not None and pct > 0:
        parts.append('<path d="%s" fill="none" stroke="%s" stroke-width="12"/>' % (_arc(0, min(1.0, pct)), col))
    if needle and pct is not None:
        a = math.pi * (1 - min(1.0, max(0.0, pct)))
        parts.append('<line x1="50" y1="50" x2="%.2f" y2="%.2f" stroke="#e8eaed" stroke-width="3" stroke-linecap="round"/>'
                     '<circle cx="50" cy="50" r="4" fill="#e8eaed"/>' % (50 + 34 * math.cos(a), 50 - 34 * math.sin(a)))
    return '<svg class="gsvg" viewBox="0 0 100 56">%s</svg>' % "".join(parts)
