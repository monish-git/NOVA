import sqlite3
from .config import DB_PATH
def init_db():
 with sqlite3.connect(DB_PATH) as db:
  db.execute("CREATE TABLE IF NOT EXISTS notes(id INTEGER PRIMARY KEY AUTOINCREMENT, body TEXT NOT NULL, created_at TEXT DEFAULT CURRENT_TIMESTAMP)")
  db.execute("CREATE TABLE IF NOT EXISTS audit(id INTEGER PRIMARY KEY AUTOINCREMENT, action TEXT, detail TEXT, status TEXT, created_at TEXT DEFAULT CURRENT_TIMESTAMP)")
  db.commit()
def save_note(body):
 with sqlite3.connect(DB_PATH) as db:
  cur=db.execute("INSERT INTO notes(body) VALUES(?)",(body,));db.commit();return cur.lastrowid
def get_notes():
 with sqlite3.connect(DB_PATH) as db:
  db.row_factory=sqlite3.Row
  return [dict(r) for r in db.execute("SELECT * FROM notes ORDER BY id DESC LIMIT 100")]
def log_action(action,detail,status):
 with sqlite3.connect(DB_PATH) as db:
  db.execute("INSERT INTO audit(action,detail,status) VALUES(?,?,?)",(action,str(detail)[:2000],status));db.commit()
def get_activity():
 with sqlite3.connect(DB_PATH) as db:
  db.row_factory=sqlite3.Row
  return [dict(r) for r in db.execute("SELECT * FROM audit ORDER BY id DESC LIMIT 100")]
