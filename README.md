# QueueEase
A first working milestone for the university QueueEase PRD/SRS. A visitor takes a token, tracks it from the same or a second browser, and sees when the selected fictional branch and service counter call it. Staff can call, start, complete, or mark a missed turn. The public board contains token numbers only. The Welcome screen separates visitor and clinic staff workspaces. English and Urdu labels are available. Each sample queue has a fictional doctor. The sample directory is stored in the database: Main and East branches have separate service queues and counters. Each queue has independent numbering, wait estimates and staff actions. Existing Main Branch tickets keep their original numbers.

## Run with Streamlit
Use Python 3.10+ (Windows: `py` may be used instead of `python`).

```text
python -m pip install -r requirements.txt
python -m streamlit run app.py
```

Open the Local URL printed by Streamlit. To try clinic reception or the counter, create a local, ignored `.streamlit/secrets.toml` or set an environment variable named `QUEUEEASE_STAFF_PIN` to a private passphrase of at least 12 characters. There is no default passphrase. Open two browser sessions. In the staff session choose **I’m clinic staff**, unlock the counter, choose a doctor, and issue a reception token by selecting a fictional patient from the fixed list. In the visitor session choose **I’m a visitor** and open **Track an existing token** using the receipt's private code. Call, start and complete service at the counter and watch the visitor status change. Public queue boards contain only token references and counts. The demo never requests real names, identification numbers, family names or medical details. Private codes are shown only on the visitor view, not the public board; treat your code like a ticket.

## Storage and deployment
The local demonstration uses `queueease.sqlite3`, a server-side file, and serializes updates. For persistent hosting configure `QUEUEEASE_DATABASE_URL` with a dedicated PostgreSQL database and configure the staff passphrase using hosting secrets. SQLite on a cloud instance is not durable. Do not publish or commit passwords, tokens, databases, or real visitor data.

The database adapter is PostgreSQL-capable, but production deployment needs PostgreSQL and real individual staff accounts, authorization, rate limiting, and operational controls. Do not use the shared demo passphrase for real service operations. This is not the whole PRD: appointments, QR check-in, SMS, account registration, administrative setup and multiple operational counters are later milestones. The wait estimate uses a simple fixed service duration, not AI or a guarantee.

## Test
```text
python -m unittest discover -s tests -v
```
