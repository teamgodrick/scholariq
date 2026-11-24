"""Study group board, mentor view, and demo data."""
import random
from datetime import date, datetime, timedelta

import db
import life


def add_post(name, text):
    text = (text or "").strip()
    if not text:
        raise ValueError("Write a message first.")
    return db.run("INSERT INTO posts(ts,name,text) VALUES(?,?,?)",
                  (datetime.now().strftime("%d %b %H:%M"), ((name or "").strip() or "Student")[:30], text[:500]))


def posts():
    return db.q("SELECT * FROM posts ORDER BY id DESC LIMIT 60")


def mentor():
    since = (date.today() - timedelta(days=13)).isoformat()
    rows = db.q("SELECT day,sleep_h,mood,score FROM class_checkins WHERE day>=? UNION ALL "
                "SELECT day,sleep_h,mood,score FROM checkins WHERE day>=?", (since, since))
    avg = lambda rs, k: round(sum(r[k] for r in rs) / len(rs), 1) if rs else None
    by_day = []
    for i in range(6, -1, -1):
        d = (date.today() - timedelta(days=i)).isoformat()
        rs = [r for r in rows if r["day"] == d]
        by_day.append({"day": d, "avg": avg(rs, "score"), "n": len(rs)})
    high = sum(1 for r in rows if r["score"] >= 65)
    return {"n": len(rows), "avg_score": avg(rows, "score"), "avg_sleep": avg(rows, "sleep_h"),
            "avg_mood": avg(rows, "mood"), "high_pct": round(high / len(rows) * 100) if rows else 0,
            "by_day": by_day,
            "overdue": db.one("SELECT COUNT(*) AS c FROM tasks WHERE done=0 AND due_date<?", (db.today(),))["c"],
            "note": "Anonymous and aggregated. No names or personal notes are ever shown to mentors."}


TABLES = ["tasks", "checkins", "class_checkins", "habits", "habit_logs", "lecture_attendance", "timetable",
          "academic_events", "subjects", "expenses", "prep", "focus", "journal", "cards", "meals", "water",
          "posts", "settings"]


def reset(keep_docs=True):
    for t in TABLES + ([] if keep_docs else ["chunks"]):
        db.run(f"DELETE FROM {t}")


def demo_seed():
    reset()
    rnd, today = random.Random(7), date.today()
    d = lambda n: (today + timedelta(days=n)).isoformat()
    db.many("INSERT INTO tasks(title,due_date,type) VALUES(?,?,?)", [
        ("DBMS internal exam", d(2), "exam"), ("OS lab record submission", d(0), "lab"),
        ("ML project milestone 2", d(5), "project"), ("Maths assignment 4", d(1), "assignment"),
        ("Computer Networks quiz", d(6), "exam"), ("Python lab viva", d(3), "lab"),
        ("Placement aptitude test", d(9), "other"), ("Return library books", d(-1), "other")])
    for n in ["Morning walk", "Revise notes 30 min", "Read 10 pages", "Sleep before 11 PM"]:
        hid = db.run("INSERT INTO habits(name) VALUES(?)", (n,))
        for i in range(1, 7):
            if rnd.random() < 0.7:
                db.run("INSERT OR IGNORE INTO habit_logs(habit_id,day) VALUES(?,?)", (hid, d(-i)))
    db.many("INSERT INTO subjects(name,attended,total) VALUES(?,?,?)",
            [("DBMS", 18, 22), ("Operating Systems", 14, 20), ("Computer Networks", 20, 23),
             ("Machine Learning", 12, 18), ("Mathematics", 21, 24)])
    db.set_setting("budget", "6000")
    db.many("INSERT INTO expenses(day,category,amount,note) VALUES(?,?,?,?)",
            [(d(-i), c, a, n) for i, (c, a, n) in enumerate([
                ("Food", 120, "Canteen lunch"), ("Transport", 60, "Bus pass top-up"), ("Study", 250, "Printouts"),
                ("Food", 90, "Dinner"), ("Fun", 300, "Movie"), ("Food", 150, "Weekend meal"),
                ("Recharge", 299, "Phone plan")]) if (today - timedelta(days=i)).month == today.month])
    life.prep_starter()
    for t in ["Arrays and strings", "Linked lists", "Resume ready"]:
        db.run("UPDATE prep SET done=1 WHERE title=?", (t,))
    db.many("INSERT INTO focus(day,minutes,label) VALUES(?,?,?)",
            [(d(-i), rnd.choice([25, 50, 75, 100]), "Study") for i in range(1, 7)])
    db.many("INSERT INTO journal(day,mood,text) VALUES(?,?,?)", [
        (d(-3), 3, "Heavy week, exams approaching, but the study plan helps."),
        (d(-2), 2, "Slept late again. Felt tired in the lab."),
        (d(-1), 4, "Good revision session and a walk in the evening.")])
    db.many("INSERT INTO cards(deck,front,back,due) VALUES(?,?,?,?)", [
        ("DBMS basics", q, a, today.isoformat()) for q, a in [
            ("What is normalization?", "Organising tables to reduce redundancy and anomalies."),
            ("What is a primary key?", "A column set that uniquely identifies each row."),
            ("What does ACID stand for?", "Atomicity, Consistency, Isolation, Durability."),
            ("What is a foreign key?", "A column referencing the primary key of another table."),
            ("Define a transaction.", "A unit of work that is committed or rolled back as a whole."),
            ("What is an index?", "A structure that speeds up lookups on a column.")]])
    db.many("INSERT INTO checkins(day,sleep_h,mood,water,score) VALUES(?,?,?,?,?)",
            [(d(-i), s, m, w, sc) for i, (s, m, w, sc) in zip(range(6, 0, -1), [
                (7.5, 4, 6, 18), (6.5, 3, 5, 36), (5.5, 3, 4, 50), (6, 2, 4, 58), (5, 2, 3, 72), (7, 4, 6, 30)])])
    db.many("INSERT INTO class_checkins(day,sleep_h,mood,water,score) VALUES(?,?,?,?,?)",
            [(d(-rnd.randint(0, 6)), round(rnd.uniform(4.5, 8.5), 1), rnd.randint(1, 5), rnd.randint(2, 8),
              rnd.randint(15, 85)) for _ in range(45)])
    db.many("INSERT INTO posts(ts,name,text) VALUES(?,?,?)", [
        ("Today 09:10", "Asha", "DBMS unit 3 notes uploaded in the shared drive."),
        ("Today 09:42", "Ravi", "Study group at the library 6 PM for the OS lab?"),
        ("Today 10:05", "Meera", "I can explain joins if anyone wants a quick session.")])
    db.set_setting("bedtime", "23:00")
    db.set_setting("display_name", "Demo")
    db.set_setting("mess_menu", "Breakfast: idli, sambar. Lunch: rice, dal, mixed veg, curd. Dinner: chapati, paneer curry.")
