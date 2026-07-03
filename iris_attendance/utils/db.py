"""
SQLite database – stores teachers, students, and iris templates.
"""
import sqlite3
import os
import pickle
from datetime import datetime

DB_PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                       "data", "iris_ams.db")


class Database:
    def __init__(self):
        os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
        self.conn = sqlite3.connect(DB_PATH, check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        self.initialize()

    # ── SCHEMA ────────────────────────────────────────────────────────────────

    def initialize(self):
        cur = self.conn.cursor()

        cur.execute("""
            CREATE TABLE IF NOT EXISTS teachers (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                name        TEXT NOT NULL,
                subject_code TEXT NOT NULL,
                iris_template BLOB,
                registered_at TEXT DEFAULT (datetime('now','localtime'))
            )
        """)

        cur.execute("""
            CREATE TABLE IF NOT EXISTS students (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                name        TEXT NOT NULL,
                roll_no     TEXT NOT NULL UNIQUE,
                iris_template BLOB,
                registered_at TEXT DEFAULT (datetime('now','localtime'))
            )
        """)

        cur.execute("""
            CREATE TABLE IF NOT EXISTS sessions (
                id           INTEGER PRIMARY KEY AUTOINCREMENT,
                subject_code TEXT NOT NULL,
                teacher_id   INTEGER,
                date         TEXT NOT NULL,
                start_time   TEXT,
                end_time     TEXT,
                status       TEXT DEFAULT 'open',   -- open | closed
                FOREIGN KEY(teacher_id) REFERENCES teachers(id)
            )
        """)

        cur.execute("""
            CREATE TABLE IF NOT EXISTS attendance_log (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                session_id  INTEGER NOT NULL,
                student_id  INTEGER NOT NULL,
                timestamp   TEXT NOT NULL,
                status      TEXT DEFAULT 'present',  -- present | manual
                FOREIGN KEY(session_id) REFERENCES sessions(id),
                FOREIGN KEY(student_id) REFERENCES students(id),
                UNIQUE(session_id, student_id)
            )
        """)

        self.conn.commit()

    # ── TEACHERS ──────────────────────────────────────────────────────────────

    def add_teacher(self, name: str, subject_code: str, iris_template) -> int:
        blob = pickle.dumps(iris_template) if iris_template is not None else None
        cur = self.conn.execute(
            "INSERT INTO teachers (name, subject_code, iris_template) VALUES (?,?,?)",
            (name, subject_code.upper(), blob)
        )
        self.conn.commit()
        return cur.lastrowid

    def update_teacher(self, teacher_id: int, name: str, subject_code: str, iris_template):
        blob = pickle.dumps(iris_template) if iris_template is not None else None
        self.conn.execute(
            "UPDATE teachers SET name=?, subject_code=?, iris_template=? WHERE id=?",
            (name, subject_code.upper(), blob, teacher_id)
        )
        self.conn.commit()

    def get_teacher_by_subject(self, subject_code: str):
        row = self.conn.execute(
            "SELECT * FROM teachers WHERE subject_code=?", (subject_code.upper(),)
        ).fetchone()
        return dict(row) if row else None

    def get_all_teachers(self):
        rows = self.conn.execute("SELECT id, name, subject_code, registered_at FROM teachers").fetchall()
        return [dict(r) for r in rows]

    def find_teacher_by_name(self, name: str):
        row = self.conn.execute(
            "SELECT * FROM teachers WHERE lower(name)=lower(?)", (name,)
        ).fetchone()
        return dict(row) if row else None

    def get_teacher_iris(self, teacher_id: int):
        row = self.conn.execute(
            "SELECT iris_template FROM teachers WHERE id=?", (teacher_id,)
        ).fetchone()
        if row and row["iris_template"]:
            return pickle.loads(row["iris_template"])
        return None

    # ── STUDENTS ──────────────────────────────────────────────────────────────

    def add_student(self, name: str, roll_no: str, iris_template) -> int:
        blob = pickle.dumps(iris_template) if iris_template is not None else None
        cur = self.conn.execute(
            "INSERT INTO students (name, roll_no, iris_template) VALUES (?,?,?)",
            (name, roll_no.upper(), blob)
        )
        self.conn.commit()
        return cur.lastrowid

    def update_student(self, student_id: int, name: str, roll_no: str, iris_template):
        blob = pickle.dumps(iris_template) if iris_template is not None else None
        self.conn.execute(
            "UPDATE students SET name=?, roll_no=?, iris_template=? WHERE id=?",
            (name, roll_no.upper(), blob, student_id)
        )
        self.conn.commit()

    def get_student_by_roll(self, roll_no: str):
        row = self.conn.execute(
            "SELECT * FROM students WHERE roll_no=?", (roll_no.upper(),)
        ).fetchone()
        return dict(row) if row else None

    def find_student_by_name(self, name: str):
        row = self.conn.execute(
            "SELECT * FROM students WHERE lower(name)=lower(?)", (name,)
        ).fetchone()
        return dict(row) if row else None

    def get_all_students(self):
        rows = self.conn.execute("SELECT id, name, roll_no, registered_at FROM students").fetchall()
        return [dict(r) for r in rows]

    def get_student_iris(self, student_id: int):
        row = self.conn.execute(
            "SELECT iris_template FROM students WHERE id=?", (student_id,)
        ).fetchone()
        if row and row["iris_template"]:
            return pickle.loads(row["iris_template"])
        return None

    def get_all_students_with_iris(self):
        rows = self.conn.execute("SELECT id, name, roll_no, iris_template FROM students").fetchall()
        result = []
        for r in rows:
            d = dict(r)
            if d["iris_template"]:
                d["iris_template"] = pickle.loads(d["iris_template"])
            result.append(d)
        return result

    def get_all_teachers_with_iris(self):
        rows = self.conn.execute("SELECT id, name, subject_code, iris_template FROM teachers").fetchall()
        result = []
        for r in rows:
            d = dict(r)
            if d["iris_template"]:
                d["iris_template"] = pickle.loads(d["iris_template"])
            result.append(d)
        return result

    # ── SESSIONS ──────────────────────────────────────────────────────────────

    def create_session(self, subject_code: str, teacher_id: int) -> int:
        today = datetime.now().strftime("%Y-%m-%d")
        now   = datetime.now().strftime("%H:%M:%S")
        cur = self.conn.execute(
            "INSERT INTO sessions (subject_code, teacher_id, date, start_time) VALUES (?,?,?,?)",
            (subject_code.upper(), teacher_id, today, now)
        )
        self.conn.commit()
        return cur.lastrowid

    def close_session(self, session_id: int):
        now = datetime.now().strftime("%H:%M:%S")
        self.conn.execute(
            "UPDATE sessions SET status='closed', end_time=? WHERE id=?",
            (now, session_id)
        )
        self.conn.commit()

    def get_last_open_session(self, subject_code: str):
        row = self.conn.execute(
            """SELECT s.*, t.name as teacher_name
               FROM sessions s
               JOIN teachers t ON t.id = s.teacher_id
               WHERE s.subject_code=? AND s.status='open'
               ORDER BY s.id DESC LIMIT 1""",
            (subject_code.upper(),)
        ).fetchone()
        return dict(row) if row else None

    def get_last_closed_session(self, subject_code: str):
        row = self.conn.execute(
            """SELECT s.*, t.name as teacher_name,
                      COUNT(al.id) as present_count
               FROM sessions s
               JOIN teachers t ON t.id = s.teacher_id
               LEFT JOIN attendance_log al ON al.session_id = s.id
               WHERE s.subject_code=? AND s.status='closed'
               GROUP BY s.id
               ORDER BY s.id DESC LIMIT 1""",
            (subject_code.upper(),)
        ).fetchone()
        return dict(row) if row else None

    # ── ATTENDANCE LOG ─────────────────────────────────────────────────────────

    def mark_present(self, session_id: int, student_id: int) -> bool:
        """Returns True if newly marked, False if duplicate."""
        try:
            ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            self.conn.execute(
                "INSERT INTO attendance_log (session_id, student_id, timestamp) VALUES (?,?,?)",
                (session_id, student_id, ts)
            )
            self.conn.commit()
            return True
        except sqlite3.IntegrityError:
            return False  # Already marked

    def get_attendance_for_session(self, session_id: int):
        rows = self.conn.execute(
            """SELECT al.*, s.name, s.roll_no
               FROM attendance_log al
               JOIN students s ON s.id = al.student_id
               WHERE al.session_id=?
               ORDER BY al.timestamp""",
            (session_id,)
        ).fetchall()
        return [dict(r) for r in rows]

    def get_sessions_for_subject(self, subject_code: str):
        rows = self.conn.execute(
            """SELECT s.*, t.name as teacher_name,
                      COUNT(al.id) as present_count
               FROM sessions s
               JOIN teachers t ON t.id = s.teacher_id
               LEFT JOIN attendance_log al ON al.session_id = s.id
               WHERE s.subject_code=?
               GROUP BY s.id
               ORDER BY s.date DESC, s.start_time DESC""",
            (subject_code.upper(),)
        ).fetchall()
        return [dict(r) for r in rows]

    def close(self):
        self.conn.close()
