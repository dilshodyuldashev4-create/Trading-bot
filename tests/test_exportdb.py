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


def _big_db(tmp_path):
    import os
    db = tmp_path / "goldbot.db"
    con = sqlite3.connect(db)
    con.execute("create table signals(id integer)")
    con.execute("insert into signals values (7)")
    con.execute("create table cache(b blob)")
    for _ in range(20):
        con.execute("insert into cache values (?)", (os.urandom(50_000),))
    con.commit()
    con.close()
    return db


def test_export_small_db_whole(tmp_path):
    import gzip
    from goldbot.health import export_db
    files, note = export_db(str(_big_db(tmp_path)), "x")
    assert [n for n, _ in files] == ["x.db.gz"] and note.startswith("вся база")
    (tmp_path / "out.db").write_bytes(gzip.decompress(files[0][1]))
    assert sqlite3.connect(tmp_path / "out.db").execute("select count(*) from cache").fetchone()[0] == 20


def test_export_too_big_keeps_trade_tables(tmp_path):
    import gzip
    from goldbot.health import export_db
    files, note = export_db(str(_big_db(tmp_path)), "x", limit=200_000)
    assert len(files) == 1 and "только таблицы" in note
    (tmp_path / "out.db").write_bytes(gzip.decompress(files[0][1]))
    con = sqlite3.connect(tmp_path / "out.db")
    assert con.execute("select id from signals").fetchone()[0] == 7
    assert not con.execute("select name from sqlite_master where name='cache'").fetchone()


def test_export_split_when_still_too_big(tmp_path):
    import gzip
    import os
    from goldbot.health import export_db
    db = tmp_path / "goldbot.db"
    con = sqlite3.connect(db)
    con.execute("create table signals(b blob)")
    for _ in range(10):
        con.execute("insert into signals values (?)", (os.urandom(50_000),))
    con.commit()
    con.close()
    files, _ = export_db(str(db), "x", limit=200_000)
    assert len(files) >= 3 and files[0][0] == "x.db.gz.001"
    gzip.decompress(b"".join(d for _, d in files))
