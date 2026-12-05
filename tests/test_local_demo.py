"""scripts/local_demo.py end to end against a real PostgreSQL. Creates and drops its OWN scratch database."""
import importlib.util
import os
import sys
import uuid
from pathlib import Path

import pytest

pytestmark = pytest.mark.skipif(not os.getenv("TEST_DB_HOST"), reason="TEST_DB_HOST not set")

import psycopg2  # noqa: E402

import db_admin  # noqa: E402

DEMO = Path(__file__).resolve().parent.parent / "scripts" / "local_demo.py"


def _args(dbname):
    return dict(
        host=os.environ["TEST_DB_HOST"], port=os.getenv("TEST_DB_PORT", "5432"), dbname=dbname,
        user=os.getenv("TEST_DB_USER", "postgres"), password=os.getenv("TEST_DB_PASSWORD", ""),
    )


@pytest.fixture
def scratch_db(monkeypatch):
    name = "demo_test_" + uuid.uuid4().hex[:8]
    admin = psycopg2.connect(**_args(os.getenv("TEST_DB_NAME", "postgres")))
    admin.autocommit = True
    with admin.cursor() as cur:
        cur.execute(f'CREATE DATABASE "{name}"')
    a = _args(name)
    for k, v in {"DB_HOST": a["host"], "DB_PORT": str(a["port"]), "DB_NAME": name, "DB_USER": a["user"], "DB_PASSWORD": a["password"]}.items():
        monkeypatch.setenv(k, v)
    db_admin.handler({"action": "init"})
    yield name
    with admin.cursor() as cur:
        cur.execute(f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)')
    admin.close()


def _load_demo():
    spec = importlib.util.spec_from_file_location("local_demo", DEMO)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_demo_stores_readings_and_reports_a_summary(scratch_db, capsys):
    demo = _load_demo()
    assert demo.main(["--batches", "3", "--seed", "11", "--anomaly-rate", "0"]) == 0
    out = capsys.readouterr().out
    assert "Summary files=3 records=15 accepted=15 rejected=0 inserted=15" in out
    with psycopg2.connect(**_args(scratch_db)) as conn, conn.cursor() as cur:
        cur.execute("SELECT count(*) FROM telemetry_readings")
        assert cur.fetchone()[0] == 15


def test_demo_with_anomalies_rejects_some_and_keeps_the_rest(scratch_db, capsys):
    demo = _load_demo()
    assert demo.main(["--batches", "4", "--seed", "5", "--anomaly-rate", "1"]) == 0
    out = capsys.readouterr().out
    summary = dict(kv.split("=") for kv in out.strip().splitlines()[-1].split()[1:])
    assert int(summary["records"]) == 20
    assert int(summary["accepted"]) + int(summary["rejected"]) == 20
    assert int(summary["rejected"]) > 0 and int(summary["inserted"]) == int(summary["accepted"])
