"""Render a readable HTML snapshot from the same data used by the map."""
import json
from datetime import datetime, timedelta, timezone
from html import escape
from pathlib import Path

JST = timezone(timedelta(hours=9))
STATE = {
    "healthy": ("受信成功", "ok"),
    "failed": ("受信未確認", "failed"),
    "stale": ("更新遅延", "waiting"),
}


def render_card(station, result, state, checked):
    label, tone = STATE[state]
    lat, lon = station["lat"], station["lon"]
    location = escape(f"https://www.openstreetmap.org/?mlat={lat}&mlon={lon}#map=15/{lat}/{lon}")
    frames = f'{result["frames"]:,} 件 / {result["bytes"]:,} B' if "frames" in result else "—"
    types = " · ".join(map(str, result.get("types", []))) or "—"
    detail = "最終確認から2時間以上経過しました。" if state == "stale" else result["detail"]
    return f'''
    <article class="card" id="{escape(station["id"])}" tabindex="-1">
      <div class="meta"><h3>{escape(station["name"])}</h3><span class="badge {tone}">{label}</span></div>
      <p class="campus">{escape(station["campus"])}</p>
      <code>{escape(station["id"])}</code>
      <p class="detail">{escape(detail)}</p>
      <dl>
        <div><dt>最終確認</dt><dd><time class="time" datetime="{checked.isoformat()}">{checked.astimezone(JST):%Y/%m/%d %H:%M:%S} JST</time></dd></div>
        <div><dt>有効フレーム</dt><dd class="frames">{frames}</dd></div>
        <div><dt>RTCMメッセージ番号</dt><dd class="types">{types}</dd></div>
        <div><dt>緯度・経度</dt><dd>{lat:.6f}° N, {lon:.6f}° E</dd></div>
      </dl>
      <div class="links"><a href="{escape(station["source"])}">配信案内</a><a href="{location}">地図で開く</a></div>
    </article>'''


def render(site):
    stations = json.loads((site / "stations.json").read_text(encoding="utf-8"))
    results = json.loads((site / "status.json").read_text(encoding="utf-8"))["stations"]
    now = datetime.now(timezone.utc)
    cards = []
    healthy = 0
    for station in stations:
        result = results[station["id"]]
        checked = datetime.fromisoformat(result["checked_at"])
        state = "stale" if now - checked > timedelta(hours=2) else result["status"]
        healthy += state == "healthy"
        cards.append(render_card(station, result, state, checked))
    index = site / "index.html"
    template = index.read_text(encoding="utf-8")
    index.write_text(
        template.replace("<!-- SUMMARY -->", f"{healthy} / {len(stations)} 局で受信")
        .replace("<!-- STATION CARDS -->", "\n".join(cards)),
        encoding="utf-8",
    )


if __name__ == "__main__":
    render(Path("site"))
