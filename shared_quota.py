"""Real SQLite transactional per-tenant/epoch weighted admission example."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path
import json
import sqlite3
import tempfile

SCHEMA = """
CREATE TABLE IF NOT EXISTS config (
    singleton INTEGER PRIMARY KEY CHECK(singleton=1),
    cap INTEGER NOT NULL CHECK(cap>=0)
);
CREATE TABLE IF NOT EXISTS usage (
    tenant TEXT NOT NULL, epoch INTEGER NOT NULL,
    spent INTEGER NOT NULL CHECK(spent>=0),
    PRIMARY KEY (tenant, epoch)
);
CREATE TABLE IF NOT EXISTS decisions (
    tenant TEXT NOT NULL, intent TEXT NOT NULL, epoch INTEGER NOT NULL,
    cost INTEGER NOT NULL CHECK(cost>0), accepted INTEGER NOT NULL CHECK(accepted IN (0,1)),
    PRIMARY KEY (tenant, intent)
);
"""
MAX_INT = (1 << 63) - 1


def valid_int(value, minimum):
    return type(value) is int and minimum <= value <= MAX_INT


class SQLiteQuota:
    """Single local file, one immutable cap; trusted epoch, no expiration."""
    def __init__(self, path, cap, timeout=5):
        if not valid_int(cap,0):
            raise ValueError("invalid cap")
        self.path = str(path)
        self.cap = cap
        self.timeout = timeout
        with closing(self.connect()) as conn:
            conn.executescript(SCHEMA)
            conn.execute("BEGIN IMMEDIATE")
            try:
                conn.execute("INSERT OR IGNORE INTO config VALUES (1,?)",(cap,))
                self.check_config(conn)
                conn.execute("COMMIT")
            except BaseException:
                conn.execute("ROLLBACK")
                raise

    def connect(self):
        return sqlite3.connect(self.path,timeout=self.timeout,isolation_level=None)

    def check_config(self,conn):
        row=conn.execute("SELECT cap FROM config WHERE singleton=1").fetchone()
        if row is None or row[0]!=self.cap:
            raise ValueError("inconsistent quota configuration")

    def decide(self, tenant, epoch, intent, cost, *, inject_failure=False):
        if (not isinstance(tenant,str) or not tenant
            or not isinstance(intent,str) or not intent
            or not valid_int(epoch,0) or not valid_int(cost,1)):
            raise ValueError("invalid immutable admission intent")
        with closing(self.connect()) as conn:
            conn.execute("BEGIN IMMEDIATE")
            try:
                self.check_config(conn)
                row=conn.execute(
                    "SELECT epoch,cost,accepted FROM decisions WHERE tenant=? AND intent=?",
                    (tenant,intent)).fetchone()
                if row is not None:
                    if row[:2]!=(epoch,cost):
                        raise ValueError("intent parameter mismatch")
                    conn.execute("COMMIT")
                    return bool(row[2])
                row=conn.execute("SELECT spent FROM usage WHERE tenant=? AND epoch=?",
                                 (tenant,epoch)).fetchone()
                used=row[0] if row else 0
                allowed=cost<=self.cap-used
                if allowed:
                    conn.execute("""INSERT INTO usage (tenant,epoch,spent) VALUES (?,?,?)
                        ON CONFLICT(tenant,epoch) DO UPDATE SET spent=excluded.spent""",
                                 (tenant,epoch,used+cost))
                if inject_failure:
                    raise RuntimeError("deliberate pre-decision rollback")
                conn.execute("INSERT INTO decisions VALUES (?,?,?,?,?)",
                             (tenant,intent,epoch,cost,int(allowed)))
                conn.execute("COMMIT")
                return allowed
            except BaseException:
                conn.execute("ROLLBACK")
                raise

    def used(self,tenant,epoch):
        with closing(self.connect()) as conn:
            row=conn.execute("SELECT spent FROM usage WHERE tenant=? AND epoch=?",
                             (tenant,epoch)).fetchone()
            return row[0] if row else 0


def main():
    with tempfile.TemporaryDirectory() as tmp:
        path=Path(tmp)/"quota.sqlite"
        q=SQLiteQuota(path,5)
        print(json.dumps({"sqlite_version":sqlite3.sqlite_version,"cap":5}))
        for intent,cost in [("first",2),("first",2),("second",4),("second",4),("third",3)]:
            allowed=q.decide("A",7,intent,cost)
            print(json.dumps({"tenant":"A","epoch":7,"intent":intent,"cost":cost,
                              "allowed":allowed,"usage":q.used("A",7)}))
        with ThreadPoolExecutor(max_workers=8) as pool:
            answers=list(pool.map(lambda n:q.decide("B",7,f"op{n}",1),range(24)))
        print(json.dumps({"tenant":"B","offered":24,"accepted":sum(answers),
                          "usage":q.used("B",7),"separate_connections":True}))
        reopened=SQLiteQuota(path,5)
        print(json.dumps({"reopened":True,"replay":reopened.decide("A",7,"first",2),
                          "usage":reopened.used("A",7)}))


if __name__=="__main__":
    main()
