# QueueEase
A first working milestone for the university QueueEase PRD/SRS. A visitor takes a token, tracks it from the same or a second browser, and sees when the selected fictional branch and service counter call it. Staff can call, start, complete, or mark a missed turn. The public board contains token numbers only. The Welcome screen separates visitor and clinic staff workspaces. English and Urdu labels are available. Each sample queue has a fictional doctor. The sample directory is stored in the database: Main and East branches have separate service queues and counters. Each queue has independent numbering, wait estimates and staff actions. Existing Main Branch tickets keep their original numbers.

## Run with Streamlit
Use Python 3.12 or newer. Windows users can substitute `py` for `python`.

```text
python -m pip install -r requirements.txt
python -m streamlit run app.py
```

Open the Local URL printed by Streamlit. To try clinic reception or the counter, create a local, ignored `.streamlit/secrets.toml` or set an environment variable named `QUEUEEASE_STAFF_PIN` to a private passphrase of at least 12 characters. There is no default passphrase. Open two browser sessions. In the staff session choose **I’m clinic staff**, unlock the counter, choose a doctor, and issue a reception token by selecting a fictional patient from the fixed list. In the visitor session choose **I’m a visitor** and open **Track an existing token** using the receipt's private code. Call the visitor, enter the private ticket code or scan the ticket with a keyboard-style QR reader, then start and complete service at the counter and watch the visitor status change. Public queue boards contain only token references and counts. The demo never requests real names, identification numbers, family names or medical details. Private codes are shown only on the visitor view, not the public board; treat your code like a ticket.

## Storage and deployment
The local demonstration uses `queueease.sqlite3`, a server-side file, and serializes updates. For persistent hosting configure `QUEUEEASE_DATABASE_URL` with a dedicated PostgreSQL database and configure the staff passphrase using hosting secrets. SQLite on a cloud instance is not durable. Do not publish or commit passwords, tokens, databases, or real visitor data.

The database adapter is PostgreSQL-capable, but production deployment needs PostgreSQL and real individual staff accounts, authorization, rate limiting, and operational controls. Do not use the shared demo passphrase for real service operations. 

## Visitor pilot
Choose Create account to generate a random sign-in key. Copy it privately before leaving the profile screen. The app stores a digest and has no account recovery. No personal details are needed. Use the profile to set travel minutes and enable departure guidance. The visitor key and the individual ticket tracking code are different. Guest tickets remain available without registration.

Appointments reserve one slot per visitor account and one visitor per service slot. A booking becomes an ordinary FIFO token on the first eligible app refresh on the same day at or after the slot in Pakistan time. Existing active tickets must finish first. There is no independent background worker. Check My token or Notifications at the scheduled time. A scheduled slot does not guarantee an exact consultation time.

Notifications are in the app. No text messages, email or OS push alerts are sent. The QR contains the private tracking code. Use a keyboard scanner or type the code at the selected staff counter. Keep the code private. Staff can see queue statistics and change the fallback duration per service. No separate administrator role exists in this demo.

The estimated wait uses the median of up to 20 recent completed service durations once five valid samples exist (1–120 minutes). Earlier estimates use the configurable duration. Time already spent in active service is deducted. Departure guidance subtracts the travel time and five extra minutes.

Use fictional data only. Launching this version adds four tables to the existing database. Existing guest tokens remain valid. SQLite data can disappear during cloud restarts. For a pilot requiring persistence, configure PostgreSQL before collecting data.

## Test
```text
python -m unittest discover -s tests -v
```

