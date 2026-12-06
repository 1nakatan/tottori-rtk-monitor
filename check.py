"""Publish an end-to-end check of the public Tottori Ntrip stream."""
import json
import socket
import time
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

from receive_ttru import HOST, REQUEST, frames


def check():
    data = bytearray()
    stage = "TCP接続"
    try:
        with socket.create_connection((HOST, 80), timeout=8) as connection:
            stage = "Ntrip受信"
            connection.sendall(REQUEST)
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
    valid = list(frames(data))
    counts = Counter((frame[3] << 4) | (frame[4] >> 4) for frame in valid)
    observations = {1077, 1087, 1097, 1127}.intersection(counts)
    return {
        "status": "healthy" if observations else "failed",
        "detail": "観測データを確認" if observations else "有効な観測データを確認できませんでした",
        "frames": len(valid),
        "bytes": sum(map(len, valid)),
        "types": sorted(counts),
    }


if __name__ == "__main__":
    result = check()
    if result["status"] == "failed":
        time.sleep(5)
        result = check()
    result["checked_at"] = datetime.now(timezone.utc).isoformat()
    Path("site/status.json").write_text(json.dumps(result, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps(result, ensure_ascii=False))
