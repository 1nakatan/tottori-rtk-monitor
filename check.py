"""Publish an end-to-end check of the public Ntrip streams."""
import json
import socket
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

from receive_ttru import frames
from rtcm_details import MSM7, describe


def check(station):
    host, port = station["host"], station["port"]
    request = (
        f'GET /{station["id"]} HTTP/1.0\r\nHost: {host}\r\n'
        "User-Agent: NTRIP RTKLIB-check/1.0\r\nAccept: */*\r\n\r\n"
    ).encode("ascii")
    data = bytearray()
    stage = "TCP接続"
    try:
        with socket.create_connection((host, port), timeout=8) as connection:
            stage = "Ntrip受信"
            connection.sendall(request)
            deadline = time.monotonic() + 30
            while time.monotonic() < deadline and len(data) < 256_000:
                connection.settimeout(max(0.01, deadline - time.monotonic()))
                try:
                    block = connection.recv(8192)
                except socket.timeout:
                    break
                if not block:
                    break
                data.extend(block)
    except OSError as exc:
        return {"status": "failed", "detail": f"{stage}でエラー: {exc}"}
    response_line = bytes(data).split(b"\r\n", 1)[0][:120]
    if response_line != b"ICY 200 OK" and not response_line.startswith((b"HTTP/1.0 200 ", b"HTTP/1.1 200 ")):
        response = response_line.decode("ascii", errors="replace") or "応答なし"
        return {"status": "failed", "detail": f"Ntrip配信を開始できませんでした（{response}）"}
    valid = list(frames(data))
    counts = Counter((frame[3] << 4) | (frame[4] >> 4) for frame in valid)
    observations = MSM7.keys() & counts.keys()
    return {
        "status": "healthy" if observations else "failed",
        "detail": "観測データを確認" if observations else "有効な観測データを確認できませんでした",
        "frames": len(valid),
        "bytes": sum(map(len, valid)),
        "types": sorted(counts),
        **describe(valid),
    }


def check_with_retry(station):
    result = check(station)
    if result["status"] == "failed":
        time.sleep(5)
        result = check(station)
    result["checked_at"] = datetime.now(timezone.utc).isoformat()
    return result


if __name__ == "__main__":
    stations = json.loads(Path("site/stations.json").read_text(encoding="utf-8"))
    with ThreadPoolExecutor(max_workers=len(stations)) as pool:
        results = {station["id"]: result for station, result in zip(stations, pool.map(check_with_retry, stations))}
    previous = json.loads(Path("previous-status.json").read_text(encoding="utf-8"))
    cutoff = datetime.now(timezone.utc).timestamp() - 7 * 86400
    history = {}
    for station_id, result in results.items():
        saved = previous.get("history", {}).get(station_id, []) + [result]
        history[station_id] = [
            entry for entry in saved
            if datetime.fromisoformat(entry["checked_at"]).timestamp() >= cutoff
        ][-168:]
    Path("site/status.json").write_text(
        json.dumps({"stations": results}, ensure_ascii=False) + "\n", encoding="utf-8",
    )
    Path("measurement-history.json").write_text(
        json.dumps({"history": history}, ensure_ascii=False) + "\n", encoding="utf-8",
    )
    print(json.dumps(results, ensure_ascii=False))
