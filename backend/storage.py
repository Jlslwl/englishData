"""SQLite persistence and one-time JSON migration."""
import json
import sqlite3
from contextlib import contextmanager
from pathlib import Path


class WordStore:
    def __init__(self, database, legacy_json, normalize):
        self.database = Path(database)
        self.database.parent.mkdir(parents=True, exist_ok=True)
        self.normalize = normalize
        with self.connection() as conn:
            conn.execute("""CREATE TABLE IF NOT EXISTS words (
                id INTEGER PRIMARY KEY, word TEXT NOT NULL, normalized TEXT NOT NULL UNIQUE,
                ipa TEXT NOT NULL, meaning TEXT NOT NULL DEFAULT '', image TEXT NOT NULL DEFAULT ''
            )""")
            columns = {row["name"] for row in conn.execute("PRAGMA table_info(words)")}
            if "grade" not in columns:
                conn.execute("ALTER TABLE words ADD COLUMN grade INTEGER")
            if "unit" not in columns:
                conn.execute("ALTER TABLE words ADD COLUMN unit TEXT NOT NULL DEFAULT ''")
            conn.execute("CREATE TABLE IF NOT EXISTS metadata (key TEXT PRIMARY KEY, value TEXT NOT NULL)")
            if not conn.execute("SELECT 1 FROM metadata WHERE key = ?", ("json_migration",)).fetchone():
                source = Path(legacy_json)
                entries = json.loads(source.read_text(encoding="utf-8")) if source.exists() else []
                for entry in entries:
                    self._insert(conn, entry, ignore=True)
                conn.execute("INSERT INTO metadata (key, value) VALUES (?, ?)", ("json_migration", "done"))

    @contextmanager
    def connection(self):
        conn = sqlite3.connect(self.database, timeout=10)
        conn.row_factory = sqlite3.Row
        try:
            with conn:
                yield conn
        finally:
            conn.close()

    def _insert(self, conn, entry, ignore=False):
        sql = "INSERT OR IGNORE" if ignore else "INSERT"
        conn.execute(sql + " INTO words (word, normalized, ipa, meaning, image, grade, unit) VALUES (?, ?, ?, ?, ?, ?, ?)",
                     (entry["word"], self.normalize(entry["word"]), entry["ipa"],
                      entry.get("meaning") or "", entry.get("image") or "", entry.get("grade"), entry.get("unit") or ""))

    def list_words(self):
        with self.connection() as conn:
            return [dict(row) for row in conn.execute("SELECT word, ipa, meaning, image, grade, unit FROM words ORDER BY id")]

    def groups(self):
        with self.connection() as conn:
            return [dict(row) for row in conn.execute(
                "SELECT DISTINCT grade, unit FROM words ORDER BY grade, unit")]

    def random_word(self, grade=None, unit=None, mode="ipa", exclude=None):
        conditions = []
        params = []
        if grade == "none":
            conditions.append("grade IS NULL")
        elif grade is not None:
            conditions.append("grade = ?")
            params.append(grade)
        if unit is not None:
            conditions.append("unit = ?")
            params.append(unit)
        if mode in ("chinese_word", "translation"):
            conditions.append("trim(meaning) <> ''")
            conditions.append("instr(trim(word), ' ') " + ("= 0" if mode == "chinese_word" else "> 0"))
        where = " WHERE " + " AND ".join(conditions) if conditions else ""
        with self.connection() as conn:
            base = "SELECT word, ipa, meaning, image, grade, unit FROM words"
            row = None
            if exclude:
                clause = (" AND " if where else " WHERE ") + "word <> ?"
                row = conn.execute(base + where + clause + " ORDER BY random() LIMIT 1", [*params, exclude]).fetchone()
            if row is None:
                row = conn.execute(base + where + " ORDER BY random() LIMIT 1", params).fetchone()
            return dict(row) if row else None

    def save(self, entry, original=None):
        with self.connection() as conn:
            if original is None:
                self._insert(conn, entry)
            else:
                cursor = conn.execute("""UPDATE words SET word=?, normalized=?, ipa=?, meaning=?, image=?, grade=?, unit=?
                    WHERE word=?""", (entry["word"], self.normalize(entry["word"]), entry["ipa"],
                                      entry.get("meaning", ""), entry.get("image", ""), entry.get("grade"), entry.get("unit", ""), original))
                if not cursor.rowcount:
                    raise ValueError("原词句不存在")

    def add_many(self, entries):
        with self.connection() as conn:
            for entry in entries:
                self._insert(conn, entry)

    def delete(self, word):
        with self.connection() as conn:
            if not conn.execute("DELETE FROM words WHERE word = ?", (word,)).rowcount:
                raise ValueError("词句不存在")
