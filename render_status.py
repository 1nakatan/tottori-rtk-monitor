"""Render a readable HTML snapshot from the same data used by the map."""
import json
from datetime import datetime, timedelta, timezone
from html import escape
from pathlib import Path
from status_charts import history_charts, strength_bars, strength_groups

JST = timezone(timedelta(hours=9))
STATE = {
    "healthy": ("受信成功", "ok"),
    "failed": ("受信未確認", "failed"),
    "stale": ("更新遅延", "waiting"),
}


def position_text(result):
    position = result.get("position")
    if not position:
        return "座標未受信"
    return f'{position["lat"]:.8f}°, {position["lon"]:.8f}° / {position["ellipsoid_height_m"]:.3f} m'


def history_row(result):
    strengths = " · ".join(
        f"{name} {value:.1f}" for name, value in sorted(strength_groups(result).items())
    ) or "—"
    checked = datetime.fromisoformat(result["checked_at"])
    return (
        f'<tr><td><time datetime="{checked.isoformat()}">{checked.astimezone(JST):%m/%d %H:%M:%S}</time></td>'
        f'<td>{STATE[result["status"]][0]}</td><td>{escape(strengths)}</td>'
        f'<td>{escape(position_text(result))}</td></tr>'
    )


def render_details(station, result, history, checked):
    history_rows = "".join(history_row(entry) for entry in reversed(history))
    return f'''
    <details class="station-details">
      <summary>詳細情報 <span class="sr-only">（{escape(station["name"])}）</span></summary>
      <h4>今回の計測 <time datetime="{checked.isoformat()}">{checked.astimezone(JST):%m/%d %H:%M:%S} JST</time></h4>
      <p>RTCM配信座標（緯度・経度・楕円体高）<br>{escape(position_text(result))}</p>
      {strength_bars(result)}
      <h4>過去7日間の計測履歴</h4>
      <p>強度はGNSSごとに衛星・信号の中央値を集計。座標は基準局が配信したアンテナ座標です。</p>
      {history_charts(history, JST)}
      <details class="measurement-table"><summary>履歴の数値データ</summary>
      <div class="table-scroll history" tabindex="0" role="region" aria-label="計測履歴">
        <table><caption>計測履歴（日本時間）</caption>
          <thead><tr><th scope="col">日時</th><th scope="col">受信状態</th><th scope="col">GNSS別 C/N₀（dB-Hz）</th><th scope="col">RTCM配信座標</th></tr></thead>
          <tbody>{history_rows}</tbody>
        </table>
      </div>
      </details>
      <p><a href="./status.json">衛星・信号別の全履歴（JSON）</a></p>
    </details>'''


def render_card(station, result, state, checked, history):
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
      {render_details(station, result, history, checked)}
    </article>'''


def render(site):
    stations = json.loads((site / "stations.json").read_text(encoding="utf-8"))
    payload = json.loads((site / "status.json").read_text(encoding="utf-8"))
    results = payload["stations"]
    history = payload.get("history", {})
    now = datetime.now(timezone.utc)
    cards = []
    healthy = 0
    for station in stations:
        result = results[station["id"]]
        checked = datetime.fromisoformat(result["checked_at"])
        state = "stale" if now - checked > timedelta(hours=2) else result["status"]
        healthy += state == "healthy"
        cards.append(render_card(station, result, state, checked, history.get(station["id"], [result])))
    index = site / "index.html"
    template = index.read_text(encoding="utf-8")
    index.write_text(
        template.replace("<!-- SUMMARY -->", f"{healthy} / {len(stations)} 局で受信")
        .replace("<!-- STATION CARDS -->", "\n".join(cards)),
        encoding="utf-8",
    )


if __name__ == "__main__":
    render(Path("site"))
