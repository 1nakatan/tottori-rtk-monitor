"""Capture TTRU-RTCM3 using a direct Ntrip v1 connection (Python 3)."""
import socket
import time
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

HOST = "gnss.mp.tottori-u.ac.jp"
REQUEST = (
    f"GET /TTRU-RTCM3 HTTP/1.0\r\nHost: {HOST}\r\n"
    "User-Agent: NTRIP RTKLIB-check/1.0\r\nAccept: */*\r\n\r\n"
).encode("ascii")


def crc24q(data):
    crc = 0
    for byte in data:
        crc ^= byte << 16
        for _ in range(8):
            crc <<= 1
            if crc & 0x1000000:
                crc ^= 0x1864CFB
    return crc


def frames(data):
    pos = 0
    while (pos := data.find(b"\xd3", pos)) >= 0 and pos + 6 <= len(data):
        size = ((data[pos + 1] & 3) << 8) + data[pos + 2]
        end = pos + 3 + size
        if (data[pos + 1] < 4 and size >= 2 and end + 3 <= len(data)
                and crc24q(data[pos:end]) == int.from_bytes(data[end:end + 3], "big")):
            yield data[pos:end + 3]
            pos = end + 3
        else:
            pos += 1


def main():
    data = bytearray()
    with socket.create_connection((HOST, 80), timeout=8) as sock:
        sock.sendall(REQUEST)
        deadline = time.monotonic() + 30
        while time.monotonic() < deadline:
            sock.settimeout(max(0.01, deadline - time.monotonic()))
            try:
                block = sock.recv(16384)
            except socket.timeout:
                break
            if not block:
                break
            data.extend(block)
    print("Response:", bytes(data[:120]).split(b"\r\n")[0])
    valid = list(frames(data))
    if not valid:
        raise SystemExit(f"Received {len(data)} bytes including headers, 0 valid RTCM3 frames")
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    path = Path(f"TTRU-{stamp}.rtcm3")
    with path.open("xb") as output:
        output.writelines(valid)
    counts = Counter((f[3] << 4) | (f[4] >> 4) for f in valid)
    print(path.resolve(), "RTCM3 message counts:", dict(sorted(counts.items())))


if __name__ == "__main__":
    try:
        main()
    except OSError as exc:
        raise SystemExit(str(exc))
