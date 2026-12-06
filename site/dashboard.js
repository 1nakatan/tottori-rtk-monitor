const states = {
  healthy: ['受信成功', 'ok', '#65e6be'],
  failed: ['受信未確認', 'failed', '#ff9e9e'],
  pending: ['結果待ち', 'waiting', '#ffd184'],
  stale: ['更新遅延', 'waiting', '#ffd184'],
};
const formatTime = new Intl.DateTimeFormat('ja-JP', {
  dateStyle: 'short', timeStyle: 'medium', timeZone: 'Asia/Tokyo',
});

async function readJson(url) {
  const response = await fetch(url, {cache: 'no-store'});
  if (!response.ok) throw Error(response.status);
  return response.json();
}

function stationCard(station) {
  const card = document.createElement('article');
  card.className = 'card';
  card.tabIndex = -1;
  card.innerHTML = '<div class="meta"><h3></h3><span class="badge"></span></div><p class="campus"></p><code></code><p class="detail"></p><dl><div><dt>最終確認</dt><dd class="time"></dd></div><div><dt>有効フレーム</dt><dd class="frames"></dd></div><div><dt>RTCMメッセージ番号</dt><dd class="types"></dd></div></dl><div class="links"><a class="source">配信案内</a><a class="location">地図で開く</a></div>';
  const set = (selector, value) => card.querySelector(selector).textContent = value;
  set('h3', station.name);
  set('.campus', station.campus);
  set('code', station.id);
  card.querySelector('.source').href = station.source;
  card.querySelector('.location').href = 'https://www.openstreetmap.org/?mlat=' + station.lat + '&mlon=' + station.lon + '#map=15/' + station.lat + '/' + station.lon;
  document.querySelector('#stations').append(card);
  return {card, set};
}

async function start() {
  const stations = await readJson('./stations.json');
  const summary = document.querySelector('#summary');
  const mapNote = document.querySelector('#map-note');
  let map;
  if (window.L) {
    map = L.map('map', {scrollWheelZoom: false});
    L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png', {
      maxZoom: 19, attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>',
    }).on('tileerror', () => { mapNote.hidden = false; }).addTo(map);
    map.fitBounds(stations.map(s => [s.lat, s.lon]), {padding: [42, 42], maxZoom: 10});
  } else {
    document.querySelector('#map').hidden = true;
    mapNote.hidden = false;
  }
  const cards = stations.map(station => {
    const entry = stationCard(station);
    const marker = map && L.circleMarker([station.lat, station.lon], {
      radius: 10, weight: 3, fillOpacity: .8,
    }).addTo(map).bindTooltip(station.name, {permanent: true, direction: 'right', offset: [10, 0]});
    marker?.on('click', () => { entry.card.focus(); entry.card.scrollIntoView({block: 'nearest'}); });
    return {...entry, station, marker};
  });

  async function refresh() {
    let data;
    try {
      data = (await readJson('./status.json')).stations;
    } catch {
      // The first deployment may not have a status file yet.
    }
    let healthy = 0;
    for (const {card, set, station, marker} of cards) {
      const result = data?.[station.id];
      const checked = Date.parse(result?.checked_at);
      const state = !Number.isFinite(checked) ? 'pending'
        : Date.now() - checked > 2 * 3600_000 ? 'stale'
        : result.status === 'healthy' ? 'healthy' : 'failed';
      const [label, tone, color] = states[state];
      healthy += Number(state === 'healthy');
      set('.badge', label);
      card.querySelector('.badge').className = 'badge ' + tone;
      set('.detail', state === 'stale' ? '最終確認から2時間以上経過しました。' : result?.detail || '監視結果を取得できません。');
      set('.time', Number.isFinite(checked) ? formatTime.format(checked) : '—');
      set('.frames', result?.frames != null ? result.frames + ' 件 / ' + result.bytes.toLocaleString('ja-JP') + ' B' : '—');
      set('.types', result?.types?.join(' · ') || '—');
      marker?.setStyle({color: '#102237', fillColor: color});
      if (marker) marker.getTooltip().getElement()?.setAttribute('aria-label', station.name + ' ' + label);
    }
    summary.textContent = data ? healthy + ' / ' + stations.length + ' 局で受信' : '結果待ち';
  }

  await refresh();
  setInterval(refresh, 60000);
}

start().catch(() => { document.querySelector('#summary').textContent = '基準局情報を取得できません'; });
