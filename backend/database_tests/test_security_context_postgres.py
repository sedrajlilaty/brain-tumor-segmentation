"""Guarded, read-only PostgreSQL context tests using the disposable test login."""

from concurrent.futures import ThreadPoolExecutor
from threading import Barrier, Event
from uuid import uuid4

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.exc import PendingRollbackError
from sqlalchemy.orm import Session

from backend.app.authorization.contracts import Principal
from backend.app.database.security_context import SecurityContextError, human_security_context
from test_postgres import database


READ = text("SELECT pg_backend_pid(), current_setting('neurovision.actor_id', true), "
            "current_setting('neurovision.scope', true)")


@pytest.mark.parametrize("ending", ["commit", "rollback", "exception"])
def test_same_physical_connection_never_leaks_actor(database, ending):
    engine = create_engine(database.engine.url, pool_size=1, max_overflow=0,
                           connect_args={"connect_timeout": 3}, pool_pre_ping=True)
    try:
        first, second = Principal(uuid4()), Principal(uuid4())
        with Session(engine) as db:
            with db.begin():
                with human_security_context(db, first):
                    pid, actor, scope = db.execute(READ).one()
                    assert (actor, scope) == (str(first.user_id), "human")
                    with pytest.raises(SecurityContextError):
                        with human_security_context(db, second):
                            pass
                    if ending == "rollback":
                        db.rollback()
                    elif ending == "exception":
                        raise RuntimeError("synthetic exception")
    except RuntimeError:
        assert ending == "exception"
    with Session(engine) as db, db.begin():
        next_pid, actor, scope = db.execute(READ).one()
        assert next_pid == pid  # PostgreSQL backend PID proves physical reuse.
        assert actor in (None, "") and scope in (None, "")
        with human_security_context(db, second):
            assert db.execute(READ).one() == (pid, str(second.user_id), "human")
    engine.dispose()


def test_concurrent_actors_are_isolated(database):
    barrier = Barrier(2)
    actors = [Principal(uuid4()), Principal(uuid4())]

    def worker(actor):
        with Session(database.engine) as db, db.begin():
            with human_security_context(db, actor):
                before = db.execute(READ).one()
                barrier.wait(timeout=5)
                after = db.execute(READ).one()
                return before, after

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(worker, actors))
    assert results[0][0][0] != results[1][0][0]
    for actor, (before, after) in zip(actors, results, strict=True):
        assert before == after
        assert before[1:] == (str(actor.user_id), "human")


def test_savepoint_cannot_reinitialize_context(database):
    with Session(database.engine) as db, db.begin():
        with human_security_context(db, Principal(uuid4())):
            with db.begin_nested():
                with pytest.raises(SecurityContextError):
                    with human_security_context(db, Principal(uuid4())):
                        pass


def test_caller_cancellation_waits_for_database_worker(database):
    """Cancelling a caller does not cancel synchronous SQL in its thread."""
    engine = create_engine(database.engine.url, pool_size=1, max_overflow=0,
                           pool_timeout=1, pool_pre_ping=True)
    entered, release = Event(), Event()
    actor = Principal(uuid4())

    def operation():
        with Session(engine) as db, db.begin():
            with human_security_context(db, actor):
                entered.set()
                assert release.wait(5)
                assert db.execute(READ).one()[1:] == (str(actor.user_id), "human")

    try:
        with ThreadPoolExecutor(max_workers=1) as pool:
            future = pool.submit(operation)
            assert entered.wait(5)
            assert not future.cancel()  # Running thread and transaction remain active.
            assert engine.pool.checkedout() == 1
            release.set()
            future.result(timeout=5)
        assert engine.pool.checkedout() == 0
        with Session(engine) as db, db.begin():
            assert all(value in (None, "") for value in db.execute(READ).one()[1:])
    finally:
        release.set()
        engine.dispose()


def test_invalidation_rolls_back_and_reconnects_without_actor(database):
    engine = create_engine(database.engine.url, pool_size=1, max_overflow=0,
                           pool_pre_ping=True)
    actor = Principal(uuid4())
    try:
        with Session(engine) as db:
            with pytest.raises(RuntimeError, match="invalidated transaction must terminate"):
                with db.begin():
                    with human_security_context(db, actor):
                        old_pid = db.execute(READ).one()[0]
                        db.connection().invalidate()
                        with pytest.raises(PendingRollbackError):
                            db.execute(READ)
                        with pytest.raises(SecurityContextError):
                            with human_security_context(db, Principal(uuid4())):
                                pytest.fail("invalid transaction must not accept another actor")
                        assert db.in_transaction()
                        raise RuntimeError("invalidated transaction must terminate")
            assert not db.in_transaction()
        assert engine.pool.checkedout() == 0
        with Session(engine) as db, db.begin():
            new_pid, actor_id, scope = db.execute(READ).one()
            assert new_pid != old_pid
            assert actor_id in (None, "") and scope in (None, "")
            with human_security_context(db, Principal(uuid4())):
                assert db.execute(READ).one()[2] == "human"
    finally:
        engine.dispose()


def test_failed_initialization_returns_clean_connection(database):
    engine = create_engine(database.engine.url, pool_size=1, max_overflow=0,
                           pool_pre_ping=True)
    try:
        with pytest.raises(SecurityContextError):
            with Session(engine) as db, db.begin():
                original_pid = db.execute(READ).one()[0]
                db.execute(text("SELECT set_config('neurovision.actor_id', 'spoofed', true)"))
                with human_security_context(db, Principal(uuid4())):
                    pytest.fail("conflicting identity must fail closed")
        assert engine.pool.checkedout() == 0
        with Session(engine) as db, db.begin():
            pid, actor_id, scope = db.execute(READ).one()
            assert pid == original_pid
            assert actor_id in (None, "") and scope in (None, "")
            with human_security_context(db, Principal(uuid4())):
                assert db.execute(READ).one()[2] == "human"
    finally:
        engine.dispose()
