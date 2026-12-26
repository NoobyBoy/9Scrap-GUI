"""Download the latest 9Scrap database from the GitHub Release.

By hand:       python Database/download.py
Automatically: main.py calls ensure_db() at startup
"""
import os
import shutil
import sqlite3
import sys
import time
from email.utils import parsedate_to_datetime
from urllib.request import urlopen

DB_URL = "https://github.com/NoobyBoy/9Scrap-GUI/releases/download/db-latest/9Scrap.db"
DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "9Scrap.db")
MAX_AGE = 24 * 60 * 60  # at startup, only look for a new DB after a day
TIMEOUT = 15


def _check(path):
    connection = sqlite3.connect(path)
    try:
        result = connection.execute("PRAGMA quick_check").fetchone()[0]
        connection.execute("SELECT 1 FROM post LIMIT 1")
    finally:
        connection.close()
    if result != "ok":
        raise ValueError(f"downloaded database is damaged: {result}")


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
                shutil.copyfileobj(response, file, 1024 * 1024)

        if os.path.getsize(temp_path) != size:
            raise ValueError("the download is incomplete")
        _check(temp_path)

        # the file date is the release date, so the next check can compare them
        os.utime(temp_path, (published, published))
        os.replace(temp_path, DB_PATH)
        return True
    finally:
        if os.path.exists(temp_path):
            os.remove(temp_path)


def ensure_db():
    """Download the DB if it is missing or old. Keep the old one if that fails."""
    exists = os.path.exists(DB_PATH)
    if exists and time.time() - os.path.getmtime(DB_PATH) < MAX_AGE:
        return
    try:
        download_db()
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
