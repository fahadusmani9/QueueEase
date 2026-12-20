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

By default notifications are in the app. WhatsApp requires a separate opt-in pilot configuration below. The QR contains the private tracking code. Use a keyboard scanner or type the code at the selected staff counter. Keep the code private. Staff can see queue statistics and change the fallback duration per service. No separate administrator role exists in this demo.

The fallback estimate uses the median of up to 20 recent completed service durations once five valid samples exist (1–120 minutes). Earlier estimates use the configurable duration. Time already spent in active service is deducted. Departure guidance subtracts the travel time and five extra minutes.

Use fictional data only. Launching this version creates any missing tables to the existing database. Existing guest tokens remain valid. SQLite data can disappear during cloud restarts. For a pilot requiring persistence, configure PostgreSQL before collecting data.

## Test
```text
python -m unittest discover -s tests -v
```


## Automatic handoff and sound

In Staff counter enable **Auto-call next** for the selected queue. Completing a visit or marking a missed turn now calls the first waiting token inside the same transaction. With no waiting visitor the counter stays idle. Verify the next ticket before starting service. Manual mode remains the default.

On My token or the signed-in notification screen select **Enable sound**. A test tone confirms activation. Keep that screen open. The next-in-line and called states use different tones. The browser may suspend audio in background tabs. No device permission or contact information is requested.

In Practice clinic, choose any doctor and a token to track. Enable Auto-call next to advance to the first waiting visitor after a visit ends. The selected visitor stays the same as their status changes. This practice register is separate from the shared queue. Batch testing runs only in the automated tests.

## Optional private phone pilot

The default demo does not collect phone numbers or send external messages. A separate operator-run pilot_alerts.py worker supports a single consenting test recipient per active ticket. Run it privately against the same database, outside the web process. Set QE_PILOT_TICKET (private tracking code) and QUEUEEASE_DATABASE_URL via private environment settings. Run python pilot_alerts.py for a simulated preview. It polls every five seconds for up to an hour and exits on call, completion, cancellation or failure.

Only after verifying the recipient, consent and provider setup, install the project requirements in the worker environment. Set TWILIO_ACCOUNT_SID, TWILIO_AUTH_TOKEN, QE_ALERT_FROM and QE_ALERT_TO (international numbers with +), QE_RECIPIENT_OPT_IN=confirmed and QE_ALERT_MODE=sms or whatsapp. WhatsApp requires approved static templates QE_WA_NEXT_SID and QE_WA_CALLED_SID. Provider charges may apply. Never commit credentials, numbers or ticket codes. Stop the worker if consent is withdrawn. No durable retries, delivery receipts or cross-restart deduplication are provided. Check the provider before restarting.

## Hackathon walkthrough

1. Open **Compare hospitals**, choose a service and enter travel minutes for each connected branch. The estimate assumes travel overlaps with remote queuing. It prefers branches reachable before the expected call, then the shortest time to service. Travel times are entered manually. Selecting a branch opens the visitor form without issuing a token.
2. Expand **Try wait prediction** to explore 72 synthetic visits. This does not populate the database. Each actual queue uses its own last 200 completed visit records. From 30 valid records, ridge regression on time of day and weekends must beat the recent median on a chronological holdout of about 20% before use. Error is measured per visit, not for the entire wait.
3. Sign in with a demo key and open **Register hospital**. Use fictional data. Under **Administration**, unlocked staff can review submissions. Approval creates an independent queue and counter in the connected catalog. The separate nearby-clinic lookup does not enroll clinics. Staff access is shared across demo sites.
4. **Administration** also shows daily activity in Pakistan time, wait to service, peak hour, a chart, aggregate CSV and model validation. Refresh the page for current analytics.

### Optional WhatsApp pilot in the app

Use either the separate worker above or integrated sending for a ticket to avoid duplicates. Default is off. In private Streamlit secrets configure QE_ALERT_MODE="whatsapp", TWILIO_ACCOUNT_SID, TWILIO_AUTH_TOKEN, QE_ALERT_FROM (approved international sender with +), QE_WA_NEXT_SID and QE_WA_CALLED_SID (approved static Twilio Content templates). Charges can apply.

Verify each recipient and obtain consent privately. Generate a unique key per ticket with Python secrets.token_urlsafe(32). Set QE_WHATSAPP_PAIRS to a JSON string mapping the lowercase hex SHA-256 digest of each UTF-8 key to the corresponding verified international number with +. Share the original key privately with that recipient. Never commit the mapping or keys. Remove retired mappings and never reuse keys.

On **My token**, a waiting visitor enters the pairing key and confirms consent. They can stop alerts there. The app claims next and called events before provider submission. Queue changes commit first. Submitted means provider acceptance only. In-flight sends cannot be recalled. Failed or interrupted sends have no automatic retries. This pilot has no delivery receipts. Use a persistent database and keep in-app tracking open.

## Hospital map without a paid API key

Open **Hospital map**, search for a town in Pakistan or allow approximate device location, then choose a radius and listing category. GPS is rounded to two decimal places in the browser. If an embedded browser blocks location access, use town search. The bundled OpenStreetMap and GeoNames extracts supply nearby results. Coverage varies. Check details directly with the facility.

- The nearest 12 listings use Haversine distance. The optional Overpass lookup checks named hospitals up to 10 km away and combines them with the extract.
- The Folium map uses OpenStreetMap tiles. Blue marks the search origin and orange the selected destination. Google Maps links provide directions without embedding a Google API key.
- **Compare driving times** requests a single OSRM travel matrix and ranks reachable destinations. **Show driving route** requests one route. Travel estimates exclude live traffic. The labelled rough estimate assumes 25 km/h and a 1.3 distance multiplier. Travel ranking does not estimate medical suitability or infer queue lengths for public facilities.
- These public services are for light interactive demos. Online searches share the approximate origin with Overpass (Private.coffee). OSRM receives origin and destinations and logs requests. Maps load third-party tiles and scripts. Route results stay in the Streamlit session. Use dedicated infrastructure for higher traffic.

[OpenStreetMap contributors](https://www.openstreetmap.org/copyright) · [OSRM via FOSSGIS](https://routing.openstreetmap.de/about.html) · [Overpass](https://overpass.private.coffee/) · [GeoNames](https://www.geonames.org/)
