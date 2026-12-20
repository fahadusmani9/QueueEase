"""Optional one-ticket notification worker. Dry run unless explicitly configured."""

import os
import re
import time
from pathlib import Path
from queue_store import QueueStore

MESSAGES = {
    "next": "QueueEase: You are next in line. Please be ready.",
    "called": "QueueEase: Your turn has arrived. Please go to your counter.",
}


def stage(row):
    if not row or row["state"] not in ("waiting", "called"):
        return "stop"
    if row["state"] == "called":
        return "called"
    return "next" if row["ahead"] == 0 else "waiting"


def monitor(track, send, pause=time.sleep, limit=720):
    # One job per opt-in ticket. Never include the bearer code in messages.
    sent = set()
    for _ in range(limit):
        status = stage(track())
        if status == "stop":
            return
        if status in MESSAGES and status not in sent:
            send(status)
            sent.add(status)
        if status == "called":
            return
        pause(5)


def sender(env):
    if env.get("QE_ALERT_MODE", "preview") == "preview":
        return lambda kind: print("SIMULATED", MESSAGES[kind], flush=True)
    if (
        env.get("QE_ALERT_MODE") not in ("sms", "whatsapp")
        or env.get("QE_RECIPIENT_OPT_IN") != "confirmed"
    ):
        raise ValueError("Explicit recipient opt-in required")
    from twilio.rest import Client

    client = Client(env["TWILIO_ACCOUNT_SID"], env["TWILIO_AUTH_TOKEN"])
    to = env["QE_ALERT_TO"]
    origin = env["QE_ALERT_FROM"]
    if not all(re.fullmatch(r"\+[1-9][0-9]{7,14}", n) for n in (to, origin)):
        raise ValueError("Use international numbers")
    if env["QE_ALERT_MODE"] == "whatsapp":
        templates = {k: env["QE_WA_" + k.upper() + "_SID"] for k in MESSAGES}
        return lambda kind: client.messages.create(
            to="whatsapp:" + to, from_="whatsapp:" + origin, content_sid=templates[kind]
        )
    return lambda kind: client.messages.create(to=to, from_=origin, body=MESSAGES[kind])


def main():
    db = QueueStore(
        os.environ.get("QUEUEEASE_DATABASE_URL")
        or "sqlite:///" + str(Path(__file__).resolve().with_name("queueease.sqlite3"))
    )
    code = os.environ["QE_PILOT_TICKET"].strip().upper()
    if not db.track(code):
        raise ValueError("Unknown ticket")
    monitor(lambda: db.track(code), sender(os.environ))


if __name__ == "__main__":
    try:
        main()
    except Exception:
        raise SystemExit(
            "Alert worker stopped. Check ticket, configuration and provider status before restarting."
        ) from None
