"""Mr Chhote ki chat memory — permanent save/load.

Problem ye thi: chat sirf Streamlit session me thi aur memory.db (sqlite)
Railway/Streamlit Cloud ki temporary (ephemeral) disk par thi. App restart /
redeploy / naya session hote hi sab bhool jata tha.

Ab 3 level hain, jo mile wahi chalega (upar wala pehle):

1. DATABASE_URL  — Postgres (Supabase free / Railway Postgres / Neon free).
   Railway Variables ya Streamlit Secrets me DATABASE_URL dalo, bas.
   Table khud ban jayegi. Ye PERMANENT hai.
2. SUPABASE_URL + SUPABASE_SERVICE_ROLE_KEY — Supabase REST API.
   Iske liye pehle Supabase SQL Editor me `supabase_setup.sql` chalana hoga
   (table banane ke liye). Ye bhi PERMANENT hai.
3. Local sqlite file (memory.db) — sirf fallback. PC par permanent hai,
   lekin Railway/Streamlit Cloud par restart/redeploy par MIT jayegi.
   Wahan chat sirf session bhar yaad rahegi jab tak DATABASE_URL na lage.

Har user ki chat alag rakhi jati hai (user_id se). Bina login wali public
app me user_id browser ke link me rehta hai (?uid=...) — wahi link bookmark
karo to purani chat wapas milegi. Memory code sidebar me bhi dikhta hai,
dusre phone par wahi code dalne se chat wapas aa jayegi.

Code me koi secret nahi hai — sab env/secrets se aata hai.
"""
import os
import uuid
import datetime


def _env(name):
    return (os.environ.get(name) or "").strip()


def _now():
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def new_id():
    return uuid.uuid4().hex


# ------------------------------------------------------------------ Postgres
class _PostgresStore:
    name = "Postgres (DATABASE_URL)"
    persistent = True
    note = "Chat permanent save ho rahi hai (Postgres)."

    def __init__(self, url):
        import psycopg  # requirements me hai; na ho to fallback chalega
        self._psycopg = psycopg
        self.url = url
        with self._conn() as c:
            c.execute(
                "CREATE TABLE IF NOT EXISTS mc_chats("
                "id TEXT PRIMARY KEY, user_id TEXT NOT NULL, title TEXT,"
                " created_at TEXT, updated_at TEXT)")
            c.execute(
                "CREATE TABLE IF NOT EXISTS mc_messages("
                "id BIGSERIAL PRIMARY KEY, chat_id TEXT NOT NULL,"
                " role TEXT, text TEXT, created_at TEXT)")
            c.execute("CREATE INDEX IF NOT EXISTS mc_chats_user "
                      "ON mc_chats(user_id, updated_at DESC)")
            c.execute("CREATE INDEX IF NOT EXISTS mc_msgs_chat "
                      "ON mc_messages(chat_id, id)")

    def _conn(self):
        return self._psycopg.connect(self.url, connect_timeout=10,
                                      autocommit=True)

    def load_chats(self, user_id, max_chats=30, max_msgs=100):
        with self._conn() as c:
            rows = c.execute(
                "SELECT id, title FROM mc_chats WHERE user_id=%s "
                "ORDER BY updated_at DESC LIMIT %s",
                (user_id, max_chats)).fetchall()
            chats = []
            for cid, title in rows:
                msgs = c.execute(
                    "SELECT role, text FROM (SELECT id, role, text FROM "
                    "mc_messages WHERE chat_id=%s ORDER BY id DESC "
                    "LIMIT %s) t ORDER BY id", (cid, max_msgs)).fetchall()
                chats.append({"id": cid, "title": title or "Nayi chat",
                              "msgs": [{"role": r, "text": t or ""}
                                       for r, t in msgs]})
            return chats

    def save_chat(self, user_id, chat):
        with self._conn() as c:
            c.execute(
                "INSERT INTO mc_chats(id,user_id,title,created_at,updated_at)"
                " VALUES(%s,%s,%s,%s,%s) ON CONFLICT(id) DO UPDATE SET "
                "title=EXCLUDED.title, updated_at=EXCLUDED.updated_at",
                (chat["id"], user_id, chat.get("title") or "Nayi chat",
                 _now(), _now()))

    def add_message(self, user_id, chat, role, text):
        self.save_chat(user_id, chat)
        with self._conn() as c:
            c.execute("INSERT INTO mc_messages(chat_id,role,text,created_at)"
                      " VALUES(%s,%s,%s,%s)",
                      (chat["id"], role, text or "", _now()))

    def clear_chat(self, user_id, chat):
        self.save_chat(user_id, chat)
        with self._conn() as c:
            c.execute("DELETE FROM mc_messages WHERE chat_id=%s",
                      (chat["id"],))


# --------------------------------------------------------------- Supabase REST
class _SupabaseStore:
    name = "Supabase"
    persistent = True
    note = "Chat permanent save ho rahi hai (Supabase)."

    def __init__(self, url, key):
        import requests
        self._s = requests.Session()
        self.base = url.rstrip("/") + "/rest/v1"
        self.headers = {"apikey": key, "Authorization": f"Bearer {key}",
                        "Content-Type": "application/json"}
        # Table hai ya nahi — na ho to error, taaki fallback chal jaye
        r = self._s.get(f"{self.base}/mc_chats",
                        params={"select": "id", "limit": 1},
                        headers=self.headers, timeout=10)
        r.raise_for_status()

    def _get(self, table, params):
        r = self._s.get(f"{self.base}/{table}", params=params,
                        headers=self.headers, timeout=15)
        r.raise_for_status()
        return r.json()

    def load_chats(self, user_id, max_chats=30, max_msgs=100):
        rows = self._get("mc_chats", {
            "select": "id,title", "user_id": f"eq.{user_id}",
            "order": "updated_at.desc", "limit": max_chats})
        chats = []
        for row in rows:
            msgs = self._get("mc_messages", {
                "select": "role,text", "chat_id": f"eq.{row['id']}",
                "order": "id.desc", "limit": max_msgs})
            chats.append({"id": row["id"],
                          "title": row.get("title") or "Nayi chat",
                          "msgs": [{"role": m["role"], "text": m.get("text") or ""}
                                   for m in reversed(msgs)]})
        return chats

    def save_chat(self, user_id, chat):
        r = self._s.post(
            f"{self.base}/mc_chats",
            params={"on_conflict": "id"},
            headers={**self.headers,
                     "Prefer": "resolution=merge-duplicates"},
            json={"id": chat["id"], "user_id": user_id,
                  "title": chat.get("title") or "Nayi chat",
                  "updated_at": _now()},
            timeout=15)
        r.raise_for_status()

    def add_message(self, user_id, chat, role, text):
        self.save_chat(user_id, chat)
        r = self._s.post(f"{self.base}/mc_messages", headers=self.headers,
                         json={"chat_id": chat["id"], "role": role,
                               "text": text or ""}, timeout=15)
        r.raise_for_status()

    def clear_chat(self, user_id, chat):
        self.save_chat(user_id, chat)
        r = self._s.delete(f"{self.base}/mc_messages",
                           params={"chat_id": f"eq.{chat['id']}"},
                           headers=self.headers, timeout=15)
        r.raise_for_status()


# -------------------------------------------------------------------- sqlite
class _SqliteStore:
    name = "Local file (sqlite)"
    persistent = False
    note = ("Chat is server ki temporary file me save ho rahi hai — "
            "app restart/redeploy par mit sakti hai. Permanent yaad ke "
            "liye Railway Variables me DATABASE_URL (Supabase free "
            "Postgres) dalo. README me step hai.")

    def __init__(self):
        import sqlite3
        self._sqlite3 = sqlite3
        path = _env("MEMORY_DB_PATH")
        if not path:
            data_dir = _env("DATA_DIR") or os.path.dirname(
                os.path.abspath(__file__))
            path = os.path.join(data_dir, "memory.db")
        self.path = path
        with self._conn() as c:
            c.execute("CREATE TABLE IF NOT EXISTS mc_chats("
                      "id TEXT PRIMARY KEY, user_id TEXT, title TEXT,"
                      " created_at TEXT, updated_at TEXT)")
            c.execute("CREATE TABLE IF NOT EXISTS mc_messages("
                      "id INTEGER PRIMARY KEY AUTOINCREMENT, chat_id TEXT,"
                      " role TEXT, text TEXT, created_at TEXT)")

    def _conn(self):
        return self._sqlite3.connect(self.path, timeout=10)

    def load_chats(self, user_id, max_chats=30, max_msgs=100):
        with self._conn() as c:
            rows = c.execute(
                "SELECT id, title FROM mc_chats WHERE user_id=? "
                "ORDER BY updated_at DESC LIMIT ?",
                (user_id, max_chats)).fetchall()
            chats = []
            for cid, title in rows:
                msgs = c.execute(
                    "SELECT role, text FROM (SELECT id, role, text FROM "
                    "mc_messages WHERE chat_id=? ORDER BY id DESC "
                    "LIMIT ?) ORDER BY id", (cid, max_msgs)).fetchall()
                chats.append({"id": cid, "title": title or "Nayi chat",
                              "msgs": [{"role": r, "text": t or ""}
                                       for r, t in msgs]})
            return chats

    def save_chat(self, user_id, chat):
        with self._conn() as c:
            c.execute(
                "INSERT INTO mc_chats(id,user_id,title,created_at,updated_at)"
                " VALUES(?,?,?,?,?) ON CONFLICT(id) DO UPDATE SET "
                "title=excluded.title, updated_at=excluded.updated_at",
                (chat["id"], user_id, chat.get("title") or "Nayi chat",
                 _now(), _now()))

    def add_message(self, user_id, chat, role, text):
        self.save_chat(user_id, chat)
        with self._conn() as c:
            c.execute("INSERT INTO mc_messages(chat_id,role,text,created_at)"
                      " VALUES(?,?,?,?)",
                      (chat["id"], role, text or "", _now()))

    def clear_chat(self, user_id, chat):
        self.save_chat(user_id, chat)
        with self._conn() as c:
            c.execute("DELETE FROM mc_messages WHERE chat_id=?",
                      (chat["id"],))


_STORE = None
_STORE_ERROR = ""


def get_store():
    """Jo permanent store mile wahi, warna sqlite. Kabhi crash nahi."""
    global _STORE, _STORE_ERROR
    if _STORE is not None:
        return _STORE
    errors = []
    db_url = _env("DATABASE_URL")
    if db_url:
        try:
            _STORE = _PostgresStore(db_url)
            return _STORE
        except Exception as e:  # galat URL / psycopg nahi — fallback
            errors.append(f"DATABASE_URL nahi chala ({type(e).__name__})")
    sb_url = _env("SUPABASE_URL")
    sb_key = _env("SUPABASE_SERVICE_ROLE_KEY") or _env("SUPABASE_KEY")
    if sb_url and sb_key:
        try:
            _STORE = _SupabaseStore(sb_url, sb_key)
            return _STORE
        except Exception as e:
            errors.append(f"Supabase nahi chala ({type(e).__name__}) — "
                          "supabase_setup.sql chalaya tha?")
    _STORE_ERROR = "; ".join(errors)
    _STORE = _SqliteStore()
    return _STORE


def status():
    """(backend naam, permanent hai?, user ko dikhane wali baat)"""
    store = get_store()
    note = store.note
    if _STORE_ERROR:
        note = _STORE_ERROR + ". " + note
    return store.name, store.persistent, note
