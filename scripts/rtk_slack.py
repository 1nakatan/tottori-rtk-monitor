#!/usr/bin/env python3
"""Turn RTK monitor history into a daily Slack digest (standard library only)."""
import argparse
import json
import os
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.request import HTTPRedirectHandler, Request, build_opener
from urllib.parse import urlsplit

DASHBOARD = "https://1nakatan.github.io/tottori-rtk-monitor/"
STATIONS = {"TTRU-RTCM3": "鳥取大学", "UH-RTCM3": "兵庫県立大学"}
JST = timezone(timedelta(hours=9))
VALID = {"healthy", "failed"}
WINDOW = timedelta(hours=48)
CLOCK_TOLERANCE = timedelta(minutes=5)

def sample(row):
    instant = datetime.fromisoformat(row["checked_at"])
    if instant.utcoffset() is None or row["status"] not in VALID:
        raise ValueError("invalid station sample")
    return instant, row["status"]

def from_history(payload):
    """Use an internally consistent snapshot from one monitor run."""
    history = payload["history"]
    stations = {}
    for station in STATIONS:
        rows = history.get(station, [])
        if not isinstance(rows, list) or not rows:
            raise ValueError(f"{station}: no measurement history")
        stations[station] = max(rows, key=lambda row: sample(row)[0])
        by_time = {}
        for row in rows:
            instant, status = sample(row)
            if instant in by_time and by_time[instant] != status:
                raise ValueError(f"{station}: conflicting measurements")
            by_time[instant] = status
    return {"stations": stations, "history": history}

def digest(data, previous, now):
    """Classify station outage and missing measurements independently."""
    events, state = [], {}
    for station, name in STATIONS.items():
        prior = previous.get(station, {})
        previous_time = sample(prior)[0] if prior else None
        rows = sorted({sample(row) for row in data["history"][station]})
        latest, latest_status = sample(data["stations"][station])
        if latest > now + CLOCK_TOLERANCE or (previous_time and latest < previous_time):
            raise ValueError(f"{station}: invalid or regressing measurement timestamp")

        outage_alerted = prior.get("outage_alerted", False)
        stale_alerted = prior.get("stale_alerted", False)
        last_success = datetime.fromisoformat(prior["last_success"]) if prior.get("last_success") else None
        first_failed = datetime.fromisoformat(prior["first_failed"]) if prior.get("first_failed") else None

        for instant, status in rows:
            if previous_time is not None and instant <= previous_time:
                continue
            if status == "healthy":
                if outage_alerted:
                    events.append((instant, name, "補正データの受信を再確認"))
                last_success, first_failed, outage_alerted = instant, None, False
            elif first_failed is None:
                first_failed = instant

        # If 48 hours passed without measuring, the station's condition is unknown.
        stale = now - latest >= WINDOW
        if stale and not stale_alerted:
            events.append((latest, name, "監視の最終測定から48時間以上経過（局の受信状態は不明。表示時刻は最終測定）"))
        elif not stale and stale_alerted:
            events.append((latest, name, "監視の測定が再開"))
        stale_alerted = stale

        # Require a failed observation taken at/after the threshold, not just a clock tick.
        baseline = last_success if last_success else first_failed
        if (not stale and latest_status == "failed" and not outage_alerted and baseline
                and latest - baseline >= WINDOW):
            label = ("最終受信から48時間以上経過し、最新の測定でも補正データを受信できず"
                     if last_success else "初回の受信失敗から48時間以上経過し、最新の測定でも受信できず")
            events.append((latest, name, label))
            outage_alerted = True

        state[station] = {
            "checked_at": latest.isoformat(), "status": latest_status,
            "last_success": last_success.isoformat() if last_success else None,
            "first_failed": first_failed.isoformat() if first_failed else None,
            "outage_alerted": outage_alerted, "stale_alerted": stale_alerted,
        }
    return sorted(events), state

class RejectRedirects(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None

def post(message):
    webhook = os.environ.get("RTK_SLACK_WEBHOOK_URL", "")
    url = urlsplit(webhook)
    if url.scheme != "https" or url.netloc != "hooks.slack.com" or not url.path.startswith("/services/"):
        raise ValueError("set RTK_SLACK_WEBHOOK_URL to a Slack Incoming Webhook")
    payload = json.dumps({"text": message, "unfurl_links": False, "unfurl_media": False}).encode()
    request = Request(webhook, data=payload, headers={"Content-Type": "application/json"}, method="POST")
    try:
        with build_opener(RejectRedirects()).open(request, timeout=20) as response:
            if response.status != 200 or response.read(100).strip() != b"ok":
                raise IOError("Slack did not acknowledge the message")
    except Exception:
        raise IOError("Slack delivery failed or is uncertain; check the channel before rerunning") from None

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--state", type=Path, default=Path("state.json"))
    parser.add_argument("--history", type=Path, required=True, help="Monitor artifact measurement-history.json")
    parser.add_argument("--dry-run", action="store_true", help="No Slack post or state changes")
    args = parser.parse_args()
    previous = json.loads(args.state.read_text(encoding="utf-8")) if args.state.exists() else {}
    data = from_history(json.loads(args.history.read_text(encoding="utf-8")))
    events, state = digest(data, previous, datetime.now(timezone.utc))
    if events:
        lines = [f"• {instant.astimezone(JST):%m/%d %H:%M} JST {name}：{label}" for instant, name, label in events]
        message = "*RTK基準局の受信状況*\n" + "\n".join(lines) + f"\n<{DASHBOARD}|RTK基準局モニター>"
        if args.dry_run:
            print(message)
        else:
            post(message)
    else:
        print("No station changes.")
    if not args.dry_run:
        args.state.parent.mkdir(parents=True, exist_ok=True)
        temp = args.state.with_suffix(".tmp")
        temp.write_text(json.dumps(state) + "\n", encoding="utf-8")
        temp.replace(args.state)

if __name__ == "__main__":
    try:
        main()
    except (KeyError, TypeError, ValueError, OSError) as error:
        print(f"RTK check not completed: {error}", file=sys.stderr)
        sys.exit(1)
