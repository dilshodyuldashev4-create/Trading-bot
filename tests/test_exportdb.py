import sqlite3
from datetime import datetime

from goldbot.health import backup_db


def test_backup_db_copies_live_db(tmp_path):
    db = tmp_path / "goldbot.db"
    con = sqlite3.connect(db)
    con.execute("create table signals(id integer)")
    con.execute("insert into signals values (1)")
    con.commit()
    out = backup_db(str(db), 7, datetime(2026, 12, 5, 22, 30))
    con.close()
    assert sqlite3.connect(out).execute("select count(*) from signals").fetchone()[0] == 1
