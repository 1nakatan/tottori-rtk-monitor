"""Render plots directly into the published HTML."""
from collections import defaultdict
from datetime import datetime
from html import escape
from math import cos, hypot, radians
from statistics import median

COLORS = ("#65e6be", "#78caff", "#f9cc75", "#c4a0ff", "#ff9db9", "#faaf76", "#aecbfa")


def strength_groups(result):
    groups = defaultdict(list)
    for signal in result.get("signals", []):
        groups[signal["gnss"]].append(signal["cn0_dbhz"])
    return {name: median(values) for name, values in groups.items()}


def strength_bars(result):
    groups = defaultdict(list)
    for signal in result.get("signals", []):
        groups[signal["gnss"]].append(signal)
    if not groups:
        return "<p>今回の観測で受信強度を取得できませんでした。</p>"
    sections = []
    for index, (name, signals) in enumerate(sorted(groups.items())):
        bars = []
        for signal in signals:
            value = signal["cn0_dbhz"]
            label = f'{signal["satellite"]} / {signal["signal_id"]}'
            bars.append(
                f'<li><span>{escape(label)}</span>'
                f'<meter min="0" max="64" value="{value}" aria-label="{escape(name + " " + label)}">{value}</meter>'
                f'<span>{value:.1f}</span></li>'
            )
        sections.append(f'<section class="signal-group" style="--series:{COLORS[index % len(COLORS)]}">'
                        f'<h5>{escape(name)}</h5><ul>{"".join(bars)}</ul></section>')
    return ('<figure class="chart"><figcaption>衛星・信号ごとの C/N₀（dB-Hz）</figcaption>'
            '<p>棒の長さは受信強度の中央値。ラベルは衛星 / RTCM信号ID。</p>'
            '<div class="signal-scroll" tabindex="0" role="region" aria-label="衛星・信号別の棒グラフ">'
            + "".join(sections) + '</div></figure>')


def line_chart(times, series, title, unit, low, high):
    if not any(value is not None for values in series.values() for value in values):
        return f'<p>{escape(title)}に表示できるデータはありません。</p>'
    span = max(1, (times[-1] - times[0]).total_seconds())
    plot = []
    legend = []
    for index, (name, values) in enumerate(series.items()):
        color = COLORS[index % len(COLORS)]
        legend.append(f'<li><span style="background:{color}"></span>{escape(name)}</li>')
        previous = None
        for i, (time, value) in enumerate(zip(times, values)):
            if value is None:
                previous = None
                continue
            x = 50 + 284 * (time - times[0]).total_seconds() / span
            y = 16 + 106 * (high - value) / (high - low)
            if previous and (time - times[i - 1]).total_seconds() <= 7200:
                x0, y0 = previous
                plot.append(f'<path d="M{x0:.1f} {y0:.1f} L{x:.1f} {y:.1f}" stroke="{color}"/>')
            plot.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="2.7" fill="{color}">'
                        f'<title>{escape(name)} · {time:%m/%d %H:%M} · {value:.2f} {escape(unit)}</title></circle>')
            previous = x, y
    axes = []
    for i in range(5):
        y = 16 + 106 * i / 4
        value = high - (high - low) * i / 4
        axes.append(f'<path class="grid" d="M48 {y} H338"/><text x="43" y="{y+4}" text-anchor="end">{value:g}</text>')
    labels = f'<text x="50" y="144">{times[0]:%m/%d %H:%M}</text>'
    if len(times) > 1:
        labels += f'<text x="336" y="144" text-anchor="end">{times[-1]:%m/%d %H:%M}</text>'
    return (
        f'<figure class="chart"><figcaption>{escape(title)}（{escape(unit)}）</figcaption>'
        f'<svg viewBox="0 0 348 153" role="img" aria-label="{escape(title)}、横軸は日本時間">'
        + "".join(axes) + "".join(plot) + labels + '</svg><ul class="chart-legend">'
        + "".join(legend) + '</ul></figure>'
    )


def history_charts(history, timezone):
    if not history:
        return ""
    times = [datetime.fromisoformat(row["checked_at"]).astimezone(timezone) for row in history]
    groups = [strength_groups(row) for row in history]
    names = sorted({name for group in groups for name in group})
    signals = {name: [group.get(name) for group in groups] for name in names}
    positions = [row.get("position") for row in history]
    reference = next((pos for pos in positions if pos), None)
    position_plot = ""
    if reference:
        north_scale = 6371008.8 * radians(1) * 100
        east_scale = north_scale * cos(radians(reference["lat"]))
        horizontal = [hypot((pos["lat"] - reference["lat"]) * north_scale,
                            (pos["lon"] - reference["lon"]) * east_scale)
                      if pos else None for pos in positions]
        vertical = [100 * (pos["ellipsoid_height_m"] - reference["ellipsoid_height_m"])
                    if pos else None for pos in positions]
        scale = max(1, max(abs(value) for value in horizontal + vertical if value is not None))
        position_plot = line_chart(times, {"水平距離": horizontal, "高さの差": vertical},
                                   "配信座標の変化（期間内の最初の有効座標が基準）", "cm", -scale, scale)
    return line_chart(times, signals, "GNSS別の受信強度の推移", "dB-Hz", 0, 64) + position_plot
