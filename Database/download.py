"""Download the latest 9Scrap database from the GitHub Release.

By hand:       python Database/download.py
Automatically: main.py calls ensure_db() at startup
"""
import os
import sqlite3
import sys
import time
from email.utils import parsedate_to_datetime
from urllib.request import urlopen

DB_URL = "https://github.com/NoobyBoy/9Scrap-GUI/releases/download/db-latest/9Scrap.db"
DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "9Scrap.db")
MAX_AGE = 24 * 60 * 60  # at startup, only look for a new DB after a day
TIMEOUT = 15

# without them, most queries of dataRequest.py read whole tables
INDEXES = {
    "ix_post_timestamp": "post (timestamp, type, user_id, id)",
    "ix_post_user": "post (user_id, timestamp)",
    "ix_post_tag_tag": "post_tag (tag_id, post_id)",
}


def _check(path):
    connection = sqlite3.connect(path)
    try:
        result = connection.execute("PRAGMA quick_check").fetchone()[0]
        connection.execute("SELECT 1 FROM post LIMIT 1")
    finally:
        connection.close()
    if result != "ok":
        raise ValueError(f"downloaded database is damaged: {result}")


def _add_indexes(path):
    """Create the missing indexes. Keep the file date, download_db() needs it."""
    connection = sqlite3.connect(path)
    try:
        existing = {name for (name,) in connection.execute("SELECT name FROM sqlite_master WHERE type = 'index'")}
        missing = [name for name in INDEXES if name not in existing]
        if not missing:
            return
        print("Indexing the database (only once per version)...", flush=True)
        modified = os.path.getmtime(path)
        with connection:
            connection.execute("BEGIN")
            for name in missing:
                connection.execute(f"CREATE INDEX {name} ON {INDEXES[name]}")
    finally:
        connection.close()
    os.utime(path, (modified, modified))


def _try_add_indexes(path):
    """The application also works without the indexes, only slower."""
    try:
        _add_indexes(path)
    except (sqlite3.Error, OSError) as error:
        print(f"Could not index the database, the application will be slower: {error}", flush=True)


def _copy(response, file, size):
    """Save the response to the file, printing the progress every 10%."""
    done = 0
    next_percent = 10
    while chunk := response.read(1024 * 1024):
        file.write(chunk)
        done += len(chunk)
        percent = done * 100 // size
        if percent >= next_percent:
            print(f"  {percent}% ({done / 1e6:.0f} / {size / 1e6:.0f} MB)", flush=True)
            next_percent = percent // 10 * 10 + 10


def download_db():
    """Get the latest DB. Return False if the local one is already up to date."""
    temp_path = f"{DB_PATH}.{os.getpid()}.part"
    try:
        with urlopen(DB_URL, timeout=TIMEOUT) as response:
            published = parsedate_to_datetime(response.headers["Last-Modified"]).timestamp()
            if os.path.exists(DB_PATH) and os.path.getmtime(DB_PATH) >= published:
                return False

            size = int(response.headers["Content-Length"])
            print(f"Downloading the database ({size / 1e6:.0f} MB)...", flush=True)
            with open(temp_path, "wb") as file:
                _copy(response, file, size)

        if os.path.getsize(temp_path) != size:
            raise ValueError("the download is incomplete")
        print("Checking the downloaded database...", flush=True)
        _check(temp_path)
        _try_add_indexes(temp_path)

        # the file date is the release date, so the next check can compare them
        os.utime(temp_path, (published, published))
        os.replace(temp_path, DB_PATH)
        return True
    finally:
        if os.path.exists(temp_path):
            os.remove(temp_path)


def ensure_db():
    """Make sure there is a recent DB, with its indexes."""
    _update_db()
    _try_add_indexes(DB_PATH)


def _update_db():
    """Download the DB if it is missing or old. Keep the old one if that fails."""
    exists = os.path.exists(DB_PATH)
    if exists and time.time() - os.path.getmtime(DB_PATH) < MAX_AGE:
        print("Database: using the local copy (less than a day old).", flush=True)
        return
    print("Database: looking for the latest version...", flush=True)
    try:
        updated = download_db()
        print("Database updated." if updated else "Database already up to date.", flush=True)
    except Exception as error:
        if not exists:
            sys.exit(f"Could not download the database: {error}")
        print(f"Could not update the database, using the current one: {error}")


if __name__ == "__main__":
    try:
        updated = download_db()
    except Exception as error:
        sys.exit(f"Could not download the database: {error}")
    print("Database updated." if updated else "Database already up to date.")
