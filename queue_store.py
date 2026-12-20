"""Transactional, independent FIFO queues for the QueueEase MVP."""

from contextlib import contextmanager
from datetime import datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo
import secrets

from sqlalchemy import (
    Column,
    DateTime,
    ForeignKey,
    Integer,
    MetaData,
    String,
    Table,
    UniqueConstraint,
    create_engine,
    event,
    func,
    insert,
    select,
    update,
)

metadata = MetaData()
queues = Table(
    "queues",
    metadata,
    Column("id", Integer, primary_key=True),
    Column("organization", String(90), nullable=False),
    Column("branch", String(90), nullable=False),
    Column("service", String(90), nullable=False),
    Column("counter", String(50), nullable=False),
    Column("next_number", Integer, nullable=False),
    Column("service_minutes", Integer, nullable=False),
)
tokens = Table(
    "tokens",
    metadata,
    Column("id", Integer, primary_key=True),
    Column("queue_id", Integer, ForeignKey("queues.id"), nullable=False),
    Column("number", Integer, nullable=False),
    Column("tracking_code", String(32), unique=True, nullable=False),
    Column("state", String(16), nullable=False),
    Column("created_at", DateTime(timezone=True), nullable=False),
    Column("updated_at", DateTime(timezone=True), nullable=False),
    UniqueConstraint("queue_id", "number"),
)
history = Table(
    "token_events",
    metadata,
    Column("id", Integer, primary_key=True),
    Column("token_id", Integer, ForeignKey("tokens.id"), nullable=False),
    Column("state", String(16), nullable=False),
    Column("at", DateTime(timezone=True), nullable=False),
)

clinic_doctors = Table(
    "qe_clinic_doctors",
    metadata,
    Column("queue_id", Integer, ForeignKey("queues.id"), primary_key=True),
    Column("display_name", String(70), nullable=False),
)
reception_tickets = Table(
    "qe_reception_tickets",
    metadata,
    Column("token_id", Integer, ForeignKey("tokens.id"), primary_key=True),
    Column("sample_alias", String(32), nullable=False),
)

# Anonymous demo accounts store a digest of an app-generated random pass.
from hashlib import sha256
from sqlalchemy import delete, Boolean
from statistics import median
from math import ceil

PK = ZoneInfo("Asia/Karachi")
SLOTS = tuple(f"{h:02d}:{m:02d}" for h in (9, 10, 11, 12, 14, 15, 16) for m in (0, 30))
passes = Table(
    "qe_demo_passes",
    metadata,
    Column("id", Integer, primary_key=True),
    Column("digest", String(64), unique=True, nullable=False),
    Column("travel", Integer, nullable=False),
    Column("reminders", Boolean, nullable=False),
)
bookings = Table(
    "qe_demo_slots",
    metadata,
    Column("uid", ForeignKey("qe_demo_passes.id"), primary_key=True),
    Column("qid", ForeignKey("queues.id"), nullable=False),
    Column("slot", String(16), nullable=False),
    UniqueConstraint("qid", "slot"),
)
ownership = Table(
    "qe_demo_ownership",
    metadata,
    Column("token_id", ForeignKey("tokens.id"), primary_key=True),
    Column("uid", ForeignKey("qe_demo_passes.id"), nullable=False),
)
inbox = Table(
    "qe_demo_notices",
    metadata,
    Column("id", Integer, primary_key=True),
    Column("uid", ForeignKey("qe_demo_passes.id"), nullable=False),
    Column("kind", String(24), nullable=False),
    Column("ref", String(60), nullable=False),
    Column("at", DateTime(timezone=True), nullable=False),
)


def local_dt(dt):
    return (dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)).astimezone(PK)


requests_table = Table(
    "qe_hospital_requests",
    metadata,
    Column("id", Integer, primary_key=True),
    Column("uid", ForeignKey("qe_demo_passes.id"), nullable=False),
    Column("hospital", String(64), nullable=False),
    Column("city", String(32), nullable=False),
    Column("branch", String(48), nullable=False),
    Column("doctor", String(58), nullable=False),
    Column("counter", String(32), nullable=False),
    Column("service", String(90), nullable=False),
    Column("minutes", Integer, nullable=False),
    Column("status", String(12), nullable=False),
    Column("queue_id", ForeignKey("queues.id"), unique=True),
)
wa = Table(
    "qe_whatsapp_optin",
    metadata,
    Column("token_id", ForeignKey("tokens.id"), primary_key=True),
    Column("pair", String(64), nullable=False, unique=True),
    Column("since", DateTime(timezone=True), nullable=False),
    Column("next_state", String(15), nullable=False),
    Column("called_state", String(15), nullable=False),
)
SERVICES = ("General enquiries", "Document collection", "Student services")

CLINIC_FLOW_VERSION = 5
SAMPLE_ALIASES = (
    "Sample Patient A",
    "Sample Patient B",
    "Sample Patient C",
    "Sample Patient D",
)
SAMPLE_DOCTORS = (
    (1, "Dr. Amina (sample)"),
    (2, "Dr. Bilal (sample)"),
    (3, "Dr. Sana (sample)"),
    (4, "Dr. Hamza (sample)"),
)
QUEUE_ID = 1
# Deterministic fictional fixtures. Never overwrite an existing configured row.
SAMPLE_QUEUES = (
    (1, "Main Branch", "General enquiries", "Counter 1", 5),
    (2, "Main Branch", "Document collection", "Counter 2", 4),
    (3, "East Branch", "General enquiries", "Counter 1", 6),
    (4, "East Branch", "Student services", "Counter 2", 8),
)
ACTIVE = ("called", "serving")
TRANSITIONS = {"called": {"serving", "missed"}, "serving": {"completed"}}


class QueueError(Exception):
    pass


def now():
    return datetime.now(timezone.utc)


def ticket(number, queue_id=QUEUE_ID):
    prefix = "QE" if queue_id == QUEUE_ID else f"QE{queue_id:02}"
    return f"{prefix}-{number:03}"


class QueueStore:
    def __init__(self, url):
        if url.startswith(("postgresql://", "postgres://")):
            url = "postgresql+psycopg://" + url.split("://", 1)[1]
        self.engine = create_engine(url, pool_pre_ping=True)
        self.sqlite = self.engine.dialect.name == "sqlite"
        if not self.sqlite and self.engine.dialect.name != "postgresql":
            raise ValueError("QueueEase supports PostgreSQL or SQLite for local demos.")
        if self.sqlite:

            @event.listens_for(self.engine, "connect")
            def set_pragmas(dbapi, _):
                cur = dbapi.cursor()
                cur.execute("PRAGMA foreign_keys=ON")
                cur.execute("PRAGMA busy_timeout=5000")
                cur.close()

        metadata.create_all(self.engine)
        # SQLite's write lock also serializes setup. PostgreSQL uses ON CONFLICT.
        entries = [
            dict(
                id=qid,
                organization="QueueEase Demo Center",
                branch=branch,
                service=service,
                counter=counter,
                next_number=1,
                service_minutes=minutes,
            )
            for qid, branch, service, counter, minutes in SAMPLE_QUEUES
        ]
        with self.engine.begin() as c:
            from sqlalchemy.dialects import postgresql, sqlite

            dialect = sqlite if self.sqlite else postgresql
            c.execute(
                dialect.insert(queues)
                .values(entries)
                .on_conflict_do_nothing(index_elements=["id"])
            )
            doctors = [
                dict(queue_id=qid, display_name=name) for qid, name in SAMPLE_DOCTORS
            ]
            c.execute(
                dialect.insert(clinic_doctors)
                .values(doctors)
                .on_conflict_do_nothing(index_elements=["queue_id"])
            )

    def catalog(self):
        fields = [
            queues.c.id,
            queues.c.organization,
            queues.c.branch,
            queues.c.service,
            queues.c.counter,
            clinic_doctors.c.display_name.label("doctor"),
        ]
        q = (
            select(*fields)
            .select_from(queues.outerjoin(clinic_doctors))
            .order_by(queues.c.id)
        )
        with self.engine.connect() as c:
            return [dict(row) for row in c.execute(q).mappings()]

    @contextmanager
    def mutate(self, queue_id):
        with self.engine.connect() as c:
            try:
                if self.sqlite:
                    c.exec_driver_sql("BEGIN IMMEDIATE")
                else:
                    c.begin()
                q = select(queues).where(queues.c.id == queue_id)
                if not self.sqlite:
                    q = q.with_for_update()
                queue = c.execute(q).mappings().first()
                if queue is None:
                    raise QueueError("unknown_queue")
                yield c, queue
                c.commit()
            except BaseException:
                c.rollback()
                raise

    def issue(self, queue_id=QUEUE_ID, *, sample_alias=None, uid=None):
        if sample_alias is not None and sample_alias not in SAMPLE_ALIASES:
            raise QueueError("invalid_sample_alias")
        self.admit(queue_id)
        with self.mutate(queue_id) as (c, queue):
            if uid:
                self._lock_user(c, uid)
                if self._current(c, uid):
                    raise QueueError("duplicate")
            return self._issue(c, queue, uid, sample_alias)

    def _issue(self, c, queue, uid, sample_alias=None):
        queue_id = queue["id"]
        waiting = c.scalar(
            select(func.count())
            .select_from(tokens)
            .where(tokens.c.queue_id == queue_id, tokens.c.state == "waiting")
        )
        if waiting >= 150:
            raise QueueError("queue_full")
        t = now()
        code = secrets.token_hex(12).upper()
        number = queue["next_number"]
        pk = c.execute(
            insert(tokens).values(
                queue_id=queue_id,
                number=number,
                tracking_code=code,
                state="waiting",
                created_at=t,
                updated_at=t,
            )
        ).inserted_primary_key[0]
        c.execute(
            update(queues).where(queues.c.id == queue_id).values(next_number=number + 1)
        )
        c.execute(insert(history).values(token_id=pk, state="waiting", at=t))
        if sample_alias:
            c.execute(
                insert(reception_tickets).values(token_id=pk, sample_alias=sample_alias)
            )
        if uid:
            c.execute(insert(ownership).values(token_id=pk, uid=uid))
            self.notice(c, uid, "waiting", ticket(number, queue_id))
        return code

    def _update(self, c, row, state):
        t = now()
        c.execute(
            update(tokens)
            .where(tokens.c.id == row["id"])
            .values(state=state, updated_at=t)
        )
        c.execute(insert(history).values(token_id=row["id"], state=state, at=t))

        uid = c.scalar(select(ownership.c.uid).where(ownership.c.token_id == row["id"]))
        if uid:
            self.notice(c, uid, state, ticket(row["number"], row["queue_id"]))

        if state in ("called", "cancelled"):
            first = c.execute(
                select(tokens.c.number, ownership.c.uid)
                .outerjoin(ownership)
                .where(
                    tokens.c.queue_id == row["queue_id"], tokens.c.state == "waiting"
                )
                .order_by(tokens.c.number)
                .limit(1)
            ).first()
            if first and first.uid and first.number > row["number"]:
                self.notice(c, first.uid, "next", ticket(first.number, row["queue_id"]))

    def cancel(self, code, queue_id=QUEUE_ID):
        with self.mutate(queue_id) as (c, _):
            row = (
                c.execute(
                    select(tokens).where(
                        tokens.c.queue_id == queue_id, tokens.c.tracking_code == code
                    )
                )
                .mappings()
                .first()
            )
            if not row or row["state"] != "waiting":
                raise QueueError("cannot_cancel")
            self._update(c, row, "cancelled")

    def call_next(self, queue_id=QUEUE_ID):
        with self.mutate(queue_id) as (c, _):
            active = c.execute(
                select(tokens.c.id).where(
                    tokens.c.queue_id == queue_id, tokens.c.state.in_(ACTIVE)
                )
            ).first()
            if active:
                raise QueueError("counter_busy")
            return self._claim(c, queue_id, allow_empty=False)

    def _claim(self, c, queue_id, *, allow_empty):
        row = (
            c.execute(
                select(tokens)
                .where(tokens.c.queue_id == queue_id, tokens.c.state == "waiting")
                .order_by(tokens.c.number)
                .limit(1)
            )
            .mappings()
            .first()
        )
        if not row and allow_empty:
            return None
        if not row:
            raise QueueError("empty")
        self._update(c, row, "called")
        return row["number"]

    def change_active(self, token_id, state, queue_id=QUEUE_ID, auto_next=False):
        with self.mutate(queue_id) as (c, _):
            row = (
                c.execute(
                    select(tokens).where(
                        tokens.c.queue_id == queue_id, tokens.c.id == token_id
                    )
                )
                .mappings()
                .first()
            )
            if not row or state not in TRANSITIONS.get(row["state"], set()):
                raise QueueError("invalid_transition")
            self._update(c, row, state)
            # Advance only after a terminal action, inside the same queue lock.
            if auto_next and state in ("completed", "missed"):
                return self._claim(c, queue_id, allow_empty=True)

    def board(self, queue_id=QUEUE_ID):
        # One SELECT so the current, waiting and completed counts cannot disagree.
        q = (
            select(tokens.c.id, tokens.c.number, tokens.c.state)
            .where(
                tokens.c.queue_id == queue_id,
                tokens.c.state.in_(("waiting", "called", "serving")),
            )
            .order_by(tokens.c.number)
        )
        with self.engine.connect() as c:
            data = [dict(row) for row in c.execute(q).mappings()]
        active = next((r for r in data if r["state"] in ACTIVE), None)
        return active, [r for r in data if r["state"] == "waiting"]

    @staticmethod
    def _today_window():
        tz = ZoneInfo("Asia/Karachi")
        day = now().astimezone(tz).date()
        start = datetime.combine(day, time.min, tzinfo=tz)
        end = datetime.combine(day + timedelta(days=1), time.min, tzinfo=tz)
        return start.astimezone(timezone.utc), end.astimezone(timezone.utc)

    def doctor_counts(self, queue_id):
        start, end = self._today_window()
        q = select(
            func.count().filter(tokens.c.state == "waiting").label("waiting"),
            func.min(tokens.c.number)
            .filter(tokens.c.state == "waiting")
            .label("next_token"),
            func.max(tokens.c.number)
            .filter(tokens.c.state.in_(ACTIVE))
            .label("current_token"),
            func.count().filter(tokens.c.state == "serving").label("with_doctor"),
            func.count()
            .filter(
                tokens.c.state == "completed",
                tokens.c.updated_at >= start,
                tokens.c.updated_at < end,
            )
            .label("served_today"),
        ).where(tokens.c.queue_id == queue_id)
        with self.engine.connect() as c:
            return dict(c.execute(q).mappings().one())

    def reception_register(self, queue_id):
        """Return only today’s reception tickets for the selected doctor, without tracking codes."""
        start, end = self._today_window()
        q = (
            select(
                tokens.c.number,
                tokens.c.state,
                tokens.c.created_at,
                reception_tickets.c.sample_alias,
            )
            .join(reception_tickets, reception_tickets.c.token_id == tokens.c.id)
            .where(
                tokens.c.queue_id == queue_id,
                tokens.c.created_at >= start,
                tokens.c.created_at < end,
            )
            .order_by(tokens.c.number)
        )
        with self.engine.connect() as c:
            return [dict(row) for row in c.execute(q).mappings()]

    def track(self, code):
        mine = tokens.alias("mine")
        ahead = tokens.alias("ahead")
        counts = (
            select(func.count())
            .select_from(ahead)
            .where(
                ahead.c.queue_id == mine.c.queue_id,
                ahead.c.number < mine.c.number,
                ahead.c.state == "waiting",
            )
            .scalar_subquery()
        )
        behind = tokens.alias("behind")
        later = (
            select(func.count())
            .select_from(behind)
            .where(
                behind.c.queue_id == mine.c.queue_id,
                behind.c.number > mine.c.number,
                behind.c.state == "waiting",
            )
            .scalar_subquery()
        )
        current = tokens.alias("active_token")
        active = (
            select(current.c.number)
            .where(current.c.queue_id == mine.c.queue_id, current.c.state.in_(ACTIVE))
            .scalar_subquery()
        )
        q = (
            select(
                mine.c.number,
                mine.c.state,
                counts.label("ahead"),
                later.label("behind"),
                active.label("active"),
                mine.c.queue_id,
                queues.c.organization,
                queues.c.branch,
                queues.c.service,
                queues.c.counter,
                queues.c.service_minutes,
                clinic_doctors.c.display_name.label("doctor"),
                reception_tickets.c.sample_alias,
            )
            .join(queues, queues.c.id == mine.c.queue_id)
            .outerjoin(clinic_doctors, clinic_doctors.c.queue_id == mine.c.queue_id)
            .outerjoin(reception_tickets, reception_tickets.c.token_id == mine.c.id)
            .where(mine.c.tracking_code == code)
        )
        with self.engine.connect() as c:
            result = c.execute(q).mappings().first()
        if not result:
            return None
        row = dict(result)
        if row["state"] == "waiting":
            with self.engine.connect() as c:
                avg, left = self.duration(c, row["queue_id"], row["service_minutes"])
            row["estimate"] = ceil(row["ahead"] * avg + left)
        else:
            row["ahead"] = row["behind"] = row["estimate"] = None
        return row

    def model(self, c, qid, default):
        from prediction import predict

        starts = history.alias("starts")
        visits = c.execute(
            select(starts.c.at, tokens.c.updated_at)
            .join_from(tokens, starts, tokens.c.id == starts.c.token_id)
            .where(
                tokens.c.queue_id == qid,
                tokens.c.state == "completed",
                starts.c.state == "serving",
            )
            .order_by(tokens.c.updated_at.desc())
            .limit(200)
        )
        rows = [(local_dt(a), (b - a).total_seconds() / 60) for a, b in visits]
        return predict(rows, now().astimezone(PK), default)

    def model_report(self, qid):
        with self.engine.connect() as c:
            default = c.scalar(
                select(queues.c.service_minutes).where(queues.c.id == qid)
            )
            return self.model(c, qid, default)

    def duration(self, c, qid, default):
        avg = self.model(c, qid, default)["minutes"]
        current = c.execute(
            select(tokens.c.state, tokens.c.updated_at).where(
                tokens.c.queue_id == qid, tokens.c.state.in_(ACTIVE)
            )
        ).first()
        if not current:
            return avg, 0
        started = current[1]
        if started.tzinfo is None:
            started = started.replace(tzinfo=timezone.utc)
        return avg, (
            max(0, avg - (now() - started).total_seconds() / 60)
            if current[0] == "serving"
            else avg
        )

    def forecast(self, qid):
        with self.engine.connect() as c:
            default = c.scalar(
                select(queues.c.service_minutes).where(queues.c.id == qid)
            )
            avg, left = self.duration(c, qid, default)
            waiting = c.scalar(
                select(func.count())
                .select_from(tokens)
                .where(tokens.c.queue_id == qid, tokens.c.state == "waiting")
            )
            return waiting, ceil(waiting * avg + left), default

    def set_minutes(self, qid, minutes):
        if not 1 <= minutes <= 120:
            raise QueueError("invalid")
        with self.mutate(qid) as (c, _):
            c.execute(
                update(queues).where(queues.c.id == qid).values(service_minutes=minutes)
            )

    def new_pass(self):
        secret = secrets.token_hex(16).upper()
        with self.engine.begin() as c:
            c.execute(
                insert(passes).values(
                    digest=sha256(secret.encode()).hexdigest(),
                    travel=10,
                    reminders=True,
                )
            )
        return secret

    def account(self, secret):
        if not secret:
            return None
        digest = sha256(secret.strip().upper().encode()).hexdigest()
        with self.engine.connect() as c:
            return (
                c.execute(
                    select(passes.c.id, passes.c.travel, passes.c.reminders).where(
                        passes.c.digest == digest
                    )
                )
                .mappings()
                .first()
            )

    def settings(self, uid, travel, alerts):
        if not 0 <= travel <= 240:
            raise QueueError("invalid")
        with self.engine.begin() as c:
            c.execute(
                update(passes)
                .where(passes.c.id == uid)
                .values(travel=travel, reminders=alerts)
            )

    def _lock_user(self, c, uid):
        c.execute(select(passes.c.id).where(passes.c.id == uid).with_for_update()).one()

    def _current(self, c, uid):
        return c.scalar(
            select(tokens.c.tracking_code)
            .join(ownership)
            .where(ownership.c.uid == uid, tokens.c.state.in_((*ACTIVE, "waiting")))
        )

    def current(self, uid):
        with self.engine.connect() as c:
            return self._current(c, uid)

    def notice(self, c, uid, kind, ref):
        c.execute(insert(inbox).values(uid=uid, kind=kind, ref=ref, at=now()))

    def notices(self, uid):
        with self.engine.connect() as c:
            return (
                c.execute(
                    select(inbox)
                    .where(inbox.c.uid == uid)
                    .order_by(inbox.c.id.desc())
                    .limit(30)
                )
                .mappings()
                .all()
            )

    def reservation(self, uid):
        with self.engine.connect() as c:
            return (
                c.execute(select(bookings).where(bookings.c.uid == uid))
                .mappings()
                .first()
            )

    def taken(self, qid, day, uid):
        with self.engine.connect() as c:
            return {
                v[-5:]
                for v in c.scalars(
                    select(bookings.c.slot).where(
                        bookings.c.qid == qid,
                        bookings.c.slot.like(str(day) + "%"),
                        bookings.c.uid != uid,
                    )
                )
            }

    def reserve(self, uid, qid, slot):
        with self.mutate(qid) as (c, q):
            self._lock_user(c, uid)
            if slot[-5:] not in SLOTS or not now() < datetime.strptime(
                slot, "%Y-%m-%d %H:%M"
            ).replace(tzinfo=PK) < now() + timedelta(days=31):
                raise QueueError("expired")
            if c.scalar(
                select(bookings.c.uid).where(
                    bookings.c.qid == qid,
                    bookings.c.slot == slot,
                    bookings.c.uid != uid,
                )
            ):
                raise QueueError("taken")
            c.execute(delete(bookings).where(bookings.c.uid == uid))
            c.execute(insert(bookings).values(uid=uid, qid=qid, slot=slot))
            self.notice(c, uid, "booked", slot + " PKT")

    def unbook(self, uid, qid, slot):
        with self.mutate(qid) as (c, q):
            self._lock_user(c, uid)
            if not c.execute(
                delete(bookings).where(
                    bookings.c.uid == uid,
                    bookings.c.qid == qid,
                    bookings.c.slot == slot,
                )
            ).rowcount:
                raise QueueError("expired")
            self.notice(c, uid, "removed", slot + " PKT")

    def admit(self, qid):
        stamp = now().astimezone(PK).strftime("%Y-%m-%d %H:%M")
        due = (
            select(bookings)
            .where(bookings.c.qid == qid, bookings.c.slot <= stamp)
            .order_by(bookings.c.slot)
        )
        with self.engine.connect() as c:
            if not c.execute(due.limit(1)).first():
                return
        with self.mutate(qid) as (c, q):
            for row in c.execute(due).mappings().all():
                uid = row["uid"]
                self._lock_user(c, uid)
                match = (
                    bookings.c.uid == uid,
                    bookings.c.qid == qid,
                    bookings.c.slot == row["slot"],
                )
                if not c.scalar(select(bookings.c.uid).where(*match)):
                    continue
                if row["slot"][:10] < stamp[:10]:
                    self.notice(c, uid, "expired", row["slot"])
                elif self._current(c, uid):
                    continue
                else:
                    try:
                        self._issue(c, q, uid)
                    except QueueError:
                        break
                    q = dict(q, next_number=q["next_number"] + 1)
                c.execute(delete(bookings).where(*match))

    def verify_start(self, token_id, code, qid):
        with self.mutate(qid) as (c, q):
            row = (
                c.execute(
                    select(tokens).where(
                        tokens.c.id == token_id,
                        tokens.c.state == "called",
                        tokens.c.queue_id == qid,
                        tokens.c.tracking_code == code.strip().upper(),
                    )
                )
                .mappings()
                .first()
            )
            if not row:
                raise QueueError("invalid_code")
            self._update(c, row, "serving")

    def register_site(
        self, uid, hospital, city, branch, doctor, counter, service, minutes
    ):
        import unicodedata

        def clean(value, limit):
            text = " ".join(value.split())
            if (
                not 1 <= len(text) <= limit
                or not any(ch.isalpha() for ch in text)
                or not all(
                    ch in " .-()" or unicodedata.category(ch)[0] in "LMN" for ch in text
                )
            ):
                raise QueueError("fields")
            return text

        values = dict(
            hospital=clean(hospital, 64),
            city=clean(city, 32),
            branch=clean(branch, 48),
            doctor=clean(doctor, 58),
            counter=clean(counter, 32),
        )
        if not uid or service not in SERVICES or not 1 <= minutes <= 120:
            raise QueueError("fields")
        with self.mutate(1) as (c, _):
            if c.scalar(
                select(requests_table.c.id).where(
                    requests_table.c.uid == uid, requests_table.c.status == "pending"
                )
            ):
                raise QueueError("pending")
            return c.execute(
                insert(requests_table).values(
                    **values,
                    service=service,
                    minutes=minutes,
                    uid=uid,
                    status="pending",
                )
            ).inserted_primary_key[0]

    def applications(self, uid=None):
        q = select(requests_table).order_by(requests_table.c.id.desc())
        q = (
            q.where(requests_table.c.uid == uid)
            if uid
            else q.where(requests_table.c.status == "pending")
        )
        with self.engine.connect() as c:
            return c.execute(q.limit(40)).mappings().all()

    def review_site(self, rid, approve):
        with self.mutate(1) as (c, _):
            row = (
                c.execute(
                    select(requests_table).where(
                        requests_table.c.id == rid, requests_table.c.status == "pending"
                    )
                )
                .mappings()
                .first()
            )
            if not row:
                raise QueueError("expired")
            qid = None
            if approve:
                branch = row["branch"] + " · " + row["city"]
                duplicate = select(queues.c.id).where(
                    func.lower(queues.c.organization) == row["hospital"].lower(),
                    func.lower(queues.c.branch) == branch.lower(),
                    func.lower(queues.c.counter) == row["counter"].lower(),
                )
                if c.scalar(duplicate):
                    raise QueueError("already_exists")
                qid = c.scalar(select(func.max(queues.c.id))) + 1
                c.execute(
                    insert(queues).values(
                        id=qid,
                        organization=row["hospital"],
                        branch=branch,
                        counter=row["counter"],
                        service=row["service"],
                        service_minutes=row["minutes"],
                        next_number=1,
                    )
                )
                c.execute(
                    insert(clinic_doctors).values(
                        queue_id=qid, display_name=row["doctor"]
                    )
                )
            c.execute(
                update(requests_table)
                .where(requests_table.c.id == rid)
                .values(status="approved" if approve else "declined", queue_id=qid)
            )
            return qid

    def summary(self, qid):
        start, end = self._today_window()
        with self.engine.connect() as c:
            rows = c.execute(
                select(tokens.c.id, tokens.c.created_at, tokens.c.state).where(
                    tokens.c.queue_id == qid,
                    tokens.c.created_at >= start,
                    tokens.c.created_at < end,
                )
            ).all()
            visits = c.execute(
                select(tokens.c.created_at, history.c.at)
                .join_from(tokens, history, tokens.c.id == history.c.token_id)
                .where(
                    tokens.c.queue_id == qid,
                    history.c.state == "serving",
                    history.c.at >= start,
                    history.c.at < end,
                )
            ).all()
        hours = [0] * 24
        for row in rows:
            hours[local_dt(row.created_at).hour] += 1
        waits = [max(0, (b - a).total_seconds() / 60) for a, b in visits]
        return dict(
            issued=len(rows),
            missed=sum(r.state == "missed" for r in rows),
            cancelled=sum(r.state == "cancelled" for r in rows),
            wait=round(sum(waits) / len(waits), 1) if waits else None,
            hours=hours,
        )

    def subscribe(self, code, pair):
        with self.engine.begin() as c:
            token = c.scalar(
                select(tokens.c.id).where(
                    tokens.c.tracking_code == code, tokens.c.state == "waiting"
                )
            )
            if not token:
                raise QueueError("expired")
            c.execute(
                insert(wa).values(
                    token_id=token,
                    pair=pair,
                    since=now(),
                    next_state="ready",
                    called_state="ready",
                )
            )

    def subscription(self, code):
        with self.engine.connect() as c:
            return (
                c.execute(
                    select(wa)
                    .join_from(wa, tokens)
                    .where(tokens.c.tracking_code == code)
                )
                .mappings()
                .first()
            )

    def unsubscribe(self, code):
        with self.engine.begin() as c:
            c.execute(
                delete(wa).where(
                    wa.c.token_id.in_(
                        select(tokens.c.id).where(tokens.c.tracking_code == code)
                    )
                )
            )

    def claim_alert(self, qid):
        with self.mutate(qid) as (c, _):
            active = c.execute(
                select(tokens.c.id, tokens.c.state).where(
                    tokens.c.queue_id == qid, tokens.c.state.in_(ACTIVE)
                )
            ).first()
            if not active:
                return []
            tid = active.id if active.state == "called" else None
            upcoming = c.scalar(
                select(tokens.c.id)
                .where(tokens.c.queue_id == qid, tokens.c.state == "waiting")
                .order_by(tokens.c.number)
                .limit(1)
            )
            jobs = []
            for token, stage in [(tid, "called"), (upcoming, "next")]:
                if token is None:
                    continue
                column = wa.c[stage + "_state"]
                pair = c.scalar(
                    select(wa.c.pair).where(wa.c.token_id == token, column == "ready")
                )
                if (
                    pair
                    and c.execute(
                        update(wa)
                        .where(
                            wa.c.token_id == token, column == "ready", wa.c.pair == pair
                        )
                        .values({column: "claimed"})
                    ).rowcount
                ):
                    jobs.append((token, pair, stage))
            return jobs

    def alert_result(self, token, pair, stage, result):
        with self.engine.begin() as c:
            c.execute(
                update(wa)
                .where(wa.c.token_id == token, wa.c.pair == pair)
                .values({wa.c[stage + "_state"]: result})
            )
