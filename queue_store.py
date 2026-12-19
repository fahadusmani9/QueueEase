"""Transactional, independent FIFO queues for the QueueEase MVP."""
from contextlib import contextmanager
from datetime import datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo
import secrets

from sqlalchemy import (
    Column, DateTime, ForeignKey, Integer, MetaData, String, Table, UniqueConstraint,
    create_engine, event, func, insert, select, update,
)

metadata = MetaData()
queues = Table("queues", metadata,
    Column("id", Integer, primary_key=True),
    Column("organization", String(90), nullable=False),
    Column("branch", String(90), nullable=False),
    Column("service", String(90), nullable=False),
    Column("counter", String(50), nullable=False),
    Column("next_number", Integer, nullable=False),
    Column("service_minutes", Integer, nullable=False))
tokens = Table("tokens", metadata,
    Column("id", Integer, primary_key=True),
    Column("queue_id", Integer, ForeignKey("queues.id"), nullable=False),
    Column("number", Integer, nullable=False),
    Column("tracking_code", String(32), unique=True, nullable=False),
    Column("state", String(16), nullable=False),
    Column("created_at", DateTime(timezone=True), nullable=False),
    Column("updated_at", DateTime(timezone=True), nullable=False),
    UniqueConstraint("queue_id", "number"))
history = Table("token_events", metadata,
    Column("id", Integer, primary_key=True),
    Column("token_id", Integer, ForeignKey("tokens.id"), nullable=False),
    Column("state", String(16), nullable=False),
    Column("at", DateTime(timezone=True), nullable=False))

clinic_doctors = Table("qe_clinic_doctors", metadata,
    Column("queue_id", Integer, ForeignKey("queues.id"), primary_key=True),
    Column("display_name", String(70), nullable=False))
reception_tickets = Table("qe_reception_tickets", metadata,
    Column("token_id", Integer, ForeignKey("tokens.id"), primary_key=True),
    Column("sample_alias", String(32), nullable=False))

CLINIC_FLOW_VERSION = 2
SAMPLE_ALIASES = ("Sample Patient A", "Sample Patient B", "Sample Patient C", "Sample Patient D")
SAMPLE_DOCTORS = ((1, "Dr. Amina (sample)"), (2, "Dr. Bilal (sample)"),
                  (3, "Dr. Sana (sample)"), (4, "Dr. Hamza (sample)"))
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
        entries = [dict(id=qid, organization="QueueEase Demo Center", branch=branch,
                        service=service, counter=counter, next_number=1, service_minutes=minutes)
                   for qid, branch, service, counter, minutes in SAMPLE_QUEUES]
        with self.engine.begin() as c:
            from sqlalchemy.dialects import postgresql, sqlite
            dialect = sqlite if self.sqlite else postgresql
            c.execute(dialect.insert(queues).values(entries).on_conflict_do_nothing(index_elements=["id"]))
            doctors = [dict(queue_id=qid, display_name=name) for qid, name in SAMPLE_DOCTORS]
            c.execute(dialect.insert(clinic_doctors).values(doctors).on_conflict_do_nothing(index_elements=["queue_id"]))

    def catalog(self):
        fields = [queues.c.id, queues.c.organization, queues.c.branch, queues.c.service, queues.c.counter,
                  clinic_doctors.c.display_name.label("doctor")]
        q = select(*fields).select_from(queues.outerjoin(clinic_doctors)).order_by(queues.c.id)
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

    def issue(self, queue_id=QUEUE_ID, *, sample_alias=None):
        if sample_alias is not None and sample_alias not in SAMPLE_ALIASES:
            raise QueueError("invalid_sample_alias")
        with self.mutate(queue_id) as (c, queue):
            waiting = c.scalar(select(func.count()).select_from(tokens).where(
                tokens.c.queue_id == queue_id, tokens.c.state == "waiting"))
            if waiting >= 150:
                raise QueueError("queue_full")
            t = now()
            code = secrets.token_hex(12).upper()
            number = queue["next_number"]
            pk = c.execute(insert(tokens).values(queue_id=queue_id, number=number,
                tracking_code=code, state="waiting", created_at=t, updated_at=t)).inserted_primary_key[0]
            c.execute(update(queues).where(queues.c.id == queue_id).values(next_number=number + 1))
            c.execute(insert(history).values(token_id=pk, state="waiting", at=t))
            if sample_alias:
                c.execute(insert(reception_tickets).values(token_id=pk, sample_alias=sample_alias))
        return code

    def _update(self, c, row, state):
        t = now()
        c.execute(update(tokens).where(tokens.c.id == row["id"]).values(state=state, updated_at=t))
        c.execute(insert(history).values(token_id=row["id"], state=state, at=t))

    def cancel(self, code, queue_id=QUEUE_ID):
        with self.mutate(queue_id) as (c, _):
            row = c.execute(select(tokens).where(tokens.c.queue_id == queue_id,
                tokens.c.tracking_code == code)).mappings().first()
            if not row or row["state"] != "waiting":
                raise QueueError("cannot_cancel")
            self._update(c, row, "cancelled")

    def call_next(self, queue_id=QUEUE_ID):
        with self.mutate(queue_id) as (c, _):
            active = c.execute(select(tokens.c.id).where(
                tokens.c.queue_id == queue_id, tokens.c.state.in_(ACTIVE))).first()
            if active:
                raise QueueError("counter_busy")
            row = c.execute(select(tokens).where(tokens.c.queue_id == queue_id,
                tokens.c.state == "waiting").order_by(tokens.c.number).limit(1)).mappings().first()
            if not row:
                raise QueueError("empty")
            self._update(c, row, "called")
            return row["number"]

    def change_active(self, token_id, state, queue_id=QUEUE_ID):
        with self.mutate(queue_id) as (c, _):
            row = c.execute(select(tokens).where(
                tokens.c.queue_id == queue_id, tokens.c.id == token_id)).mappings().first()
            if not row or state not in TRANSITIONS.get(row["state"], set()):
                raise QueueError("invalid_transition")
            self._update(c, row, state)

    def board(self, queue_id=QUEUE_ID):
        # One SELECT so the current, waiting and completed counts cannot disagree.
        q = select(tokens.c.id, tokens.c.number, tokens.c.state).where(
            tokens.c.queue_id == queue_id, tokens.c.state.in_(("waiting", "called", "serving"))
        ).order_by(tokens.c.number)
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
            func.max(tokens.c.number).filter(tokens.c.state.in_(ACTIVE)).label("current_token"),
            func.count().filter(tokens.c.state == "serving").label("with_doctor"),
            func.count().filter(tokens.c.state == "completed", tokens.c.updated_at >= start,
                                tokens.c.updated_at < end).label("served_today"),
        ).where(tokens.c.queue_id == queue_id)
        with self.engine.connect() as c:
            return dict(c.execute(q).mappings().one())

    def reception_register(self, queue_id):
        """Return only today’s reception tickets for the selected doctor, without tracking codes."""
        start, end = self._today_window()
        q = select(tokens.c.number, tokens.c.state, tokens.c.created_at,
                   reception_tickets.c.sample_alias).join(
            reception_tickets, reception_tickets.c.token_id == tokens.c.id).where(
            tokens.c.queue_id == queue_id, tokens.c.created_at >= start,
            tokens.c.created_at < end).order_by(tokens.c.number)
        with self.engine.connect() as c:
            return [dict(row) for row in c.execute(q).mappings()]

    def track(self, code):
        mine = tokens.alias("mine")
        ahead = tokens.alias("ahead")
        counts = select(func.count()).select_from(ahead).where(ahead.c.queue_id == mine.c.queue_id,
            ahead.c.number < mine.c.number, ahead.c.state == "waiting").scalar_subquery()
        behind = tokens.alias("behind")
        later = select(func.count()).select_from(behind).where(behind.c.queue_id == mine.c.queue_id,
            behind.c.number > mine.c.number, behind.c.state == "waiting").scalar_subquery()
        current = tokens.alias("active_token")
        active = select(current.c.number).where(current.c.queue_id == mine.c.queue_id,
            current.c.state.in_(ACTIVE)).scalar_subquery()
        q = select(mine.c.number, mine.c.state, counts.label("ahead"), later.label("behind"),
                   active.label("active"), mine.c.queue_id, queues.c.branch, queues.c.service,
                   queues.c.counter, queues.c.service_minutes,
                   clinic_doctors.c.display_name.label("doctor"), reception_tickets.c.sample_alias).join(
            queues, queues.c.id == mine.c.queue_id).outerjoin(
            clinic_doctors, clinic_doctors.c.queue_id == mine.c.queue_id).outerjoin(
            reception_tickets, reception_tickets.c.token_id == mine.c.id).where(mine.c.tracking_code == code)
        with self.engine.connect() as c:
            result = c.execute(q).mappings().first()
        if not result:
            return None
        row = dict(result)
        if row["state"] == "waiting":
            row["estimate"] = (row["ahead"] + (row["active"] is not None)) * row["service_minutes"]
        else:
            row["ahead"] = row["behind"] = row["estimate"] = None
        return row
