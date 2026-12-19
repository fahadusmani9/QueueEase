"""Transactional one-counter FIFO queue for the QueueEase MVP."""
from contextlib import contextmanager
from datetime import datetime, timezone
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

QUEUE_ID = 1
ACTIVE = ("called", "serving")
TRANSITIONS = {"called": {"serving", "missed"}, "serving": {"completed"}}


class QueueError(Exception):
    pass


def now():
    return datetime.now(timezone.utc)


def ticket(number):
    return "QE-{:03d}".format(number)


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
        entry = dict(id=QUEUE_ID, organization="QueueEase Demo Center",
                     branch="Main Branch", service="General enquiries",
                     counter="Counter 1", next_number=1, service_minutes=5)
        with self.engine.begin() as c:
            from sqlalchemy.dialects import postgresql, sqlite
            dialect = sqlite if self.sqlite else postgresql
            c.execute(dialect.insert(queues).values(**entry).on_conflict_do_nothing(index_elements=["id"]))

    @contextmanager
    def mutate(self):
        with self.engine.connect() as c:
            try:
                if self.sqlite:
                    c.exec_driver_sql("BEGIN IMMEDIATE")
                else:
                    c.begin()
                q = select(queues).where(queues.c.id == QUEUE_ID)
                if not self.sqlite:
                    q = q.with_for_update()
                queue = c.execute(q).mappings().one()
                yield c, queue
                c.commit()
            except BaseException:
                c.rollback()
                raise

    def issue(self):
        with self.mutate() as (c, queue):
            waiting = c.scalar(select(func.count()).select_from(tokens).where(
                tokens.c.queue_id == QUEUE_ID, tokens.c.state == "waiting"))
            if waiting >= 150:
                raise QueueError("queue_full")
            t = now()
            code = secrets.token_hex(12).upper()
            number = queue["next_number"]
            pk = c.execute(insert(tokens).values(queue_id=QUEUE_ID, number=number,
                tracking_code=code, state="waiting", created_at=t, updated_at=t)).inserted_primary_key[0]
            c.execute(update(queues).where(queues.c.id == QUEUE_ID).values(next_number=number + 1))
            c.execute(insert(history).values(token_id=pk, state="waiting", at=t))
        return code

    def _update(self, c, row, state):
        t = now()
        c.execute(update(tokens).where(tokens.c.id == row["id"]).values(state=state, updated_at=t))
        c.execute(insert(history).values(token_id=row["id"], state=state, at=t))

    def cancel(self, code):
        with self.mutate() as (c, _):
            row = c.execute(select(tokens).where(tokens.c.queue_id == QUEUE_ID,
                tokens.c.tracking_code == code)).mappings().first()
            if not row or row["state"] != "waiting":
                raise QueueError("cannot_cancel")
            self._update(c, row, "cancelled")

    def call_next(self):
        with self.mutate() as (c, _):
            active = c.execute(select(tokens.c.id).where(
                tokens.c.queue_id == QUEUE_ID, tokens.c.state.in_(ACTIVE))).first()
            if active:
                raise QueueError("counter_busy")
            row = c.execute(select(tokens).where(tokens.c.queue_id == QUEUE_ID,
                tokens.c.state == "waiting").order_by(tokens.c.number).limit(1)).mappings().first()
            if not row:
                raise QueueError("empty")
            self._update(c, row, "called")
            return row["number"]

    def change_active(self, token_id, state):
        with self.mutate() as (c, _):
            row = c.execute(select(tokens).where(
                tokens.c.queue_id == QUEUE_ID, tokens.c.id == token_id)).mappings().first()
            if not row or state not in TRANSITIONS.get(row["state"], set()):
                raise QueueError("invalid_transition")
            self._update(c, row, state)

    def board(self):
        # One SELECT so the current, waiting and completed counts cannot disagree.
        q = select(tokens.c.id, tokens.c.number, tokens.c.state).where(
            tokens.c.queue_id == QUEUE_ID, tokens.c.state.in_(("waiting", "called", "serving"))
        ).order_by(tokens.c.number)
        with self.engine.connect() as c:
            data = [dict(row) for row in c.execute(q).mappings()]
        active = next((r for r in data if r["state"] in ACTIVE), None)
        return active, [r for r in data if r["state"] == "waiting"]

    def track(self, code):
        mine = tokens.alias("mine")
        ahead = tokens.alias("ahead")
        counts = select(func.count()).select_from(ahead).where(ahead.c.queue_id == mine.c.queue_id,
            ahead.c.number < mine.c.number, ahead.c.state == "waiting").scalar_subquery()
        current = tokens.alias("active_token")
        active = select(current.c.number).where(current.c.queue_id == mine.c.queue_id,
            current.c.state.in_(ACTIVE)).scalar_subquery()
        q = select(mine.c.number, mine.c.state, counts.label("ahead"),
                   active.label("active"), queues.c.service_minutes).join(
            queues, queues.c.id == mine.c.queue_id).where(
                mine.c.queue_id == QUEUE_ID, mine.c.tracking_code == code)
        with self.engine.connect() as c:
            result = c.execute(q).mappings().first()
        if not result:
            return None
        row = dict(result)
        if row["state"] == "waiting":
            row["estimate"] = (row["ahead"] + (row["active"] is not None)) * row["service_minutes"]
        else:
            row["ahead"] = row["estimate"] = None
        return row
