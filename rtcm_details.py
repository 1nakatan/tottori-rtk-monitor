"""Read RTCM 1005/1006 antenna coordinates and MSM7 C/N₀ fields."""
from collections import defaultdict
from math import atan2, cos, degrees, hypot, sin, sqrt
from statistics import median

MSM7 = {1077: ("GPS", "G"), 1087: ("GLONASS", "R"), 1097: ("Galileo", "E"),
        1107: ("SBAS", "S"), 1117: ("QZSS", "J"), 1127: ("BeiDou", "C"),
        1137: ("NavIC", "I")}


def antenna_position(bits):
    # The three signed 38-bit ECEF coordinates use units of 0.1 mm.
    def coordinate(start):
        value = int(bits[start:start + 38], 2)
        return (value - (1 << 38) if value & (1 << 37) else value) / 10000

    x, y, z = (coordinate(start) for start in (34, 74, 114))
    horizontal = hypot(x, y)
    if not 6_000_000 < hypot(horizontal, z) < 7_000_000:
        return None

    # Bowring conversion to WGS84 geodetic coordinates.
    a = 6378137.0
    b = a * (1 - 1 / 298.257223563)
    e2 = 1 - (b / a) ** 2
    theta = atan2(z * a, horizontal * b)
    latitude = atan2(z + e2 / (1 - e2) * b * sin(theta) ** 3,
                     horizontal - e2 * a * cos(theta) ** 3)
    height = horizontal * cos(latitude) + z * sin(latitude) - a * sqrt(1 - e2 * sin(latitude) ** 2)
    return {"lat": round(degrees(latitude), 8), "lon": round(degrees(atan2(y, x)), 8),
            "ellipsoid_height_m": round(height, 3)}


def signal_strengths(bits):
    satellites = [i for i, flag in enumerate(bits[73:137], 1) if flag == "1"]
    signals = [i for i, flag in enumerate(bits[137:169], 1) if flag == "1"]
    pairs = [(sat, signal) for sat in satellites for signal in signals]
    mask_end = 169 + len(pairs)
    cells = [pair for pair, flag in zip(pairs, bits[169:mask_end]) if flag == "1"]
    # MSM7 groups fields by type. C/N₀ follows satellite fields and
    # pseudorange, phase, lock time, and half-cycle fields for each cell.
    start = mask_end + 36 * len(satellites) + 55 * len(cells)
    if len(bits) < start + 25 * len(cells):
        return
    for index, pair in enumerate(cells):
        offset = start + index * 10
        raw = int(bits[offset:offset + 10], 2)
        if raw:
            yield pair, raw / 16


def describe(frames):
    samples = defaultdict(list)
    position = None
    for frame in frames:
        bits = "".join(f"{byte:08b}" for byte in frame[3:-3])
        message = int(bits[:12], 2)
        if message in (1005, 1006) and len(bits) >= 152:
            position = antenna_position(bits) or position
        elif message in MSM7 and len(bits) >= 169:
            name, prefix = MSM7[message]
            for (sat, signal), strength in signal_strengths(bits):
                samples[name, f"{prefix}{sat:02d}", signal].append(strength)
    signals = [
        {"gnss": gnss, "satellite": sat, "signal_id": signal,
         "cn0_dbhz": round(median(values), 2)}
        for (gnss, sat, signal), values in sorted(samples.items())
    ]
    return {"position": position, "signals": signals}
