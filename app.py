import os
import json
import sqlite3
from pathlib import Path

from flask import Flask, render_template, request, redirect, url_for, flash
from flask_login import (
    LoginManager, UserMixin, login_user, logout_user,
    login_required, current_user
)
from werkzeug.security import generate_password_hash, check_password_hash

# ================================
#            Path / Config
# ================================

BASE_DIR = Path(__file__).parent
DATA_DIR = BASE_DIR / "data"          # เก็บไฟล์งาน/ตั้งค่าแยกตามผู้ใช้
DB_PATH = BASE_DIR / "users.db"       # เก็บ username + รหัสผ่าน (hash)

DATA_DIR.mkdir(exist_ok=True)

DEFAULT_SETTINGS = {"notify_days_before": 1}

app = Flask(__name__)
# บน production ต้องตั้งค่า SECRET_KEY ผ่าน environment variable เสมอ
# (ดูวิธีตั้งใน README) ค่าด้านล่างเป็นแค่ fallback ตอนรันทดสอบในเครื่อง
app.secret_key = os.environ.get("SECRET_KEY", "dev-only-change-me-before-deploy")

login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = "login"
login_manager.login_message = "กรุณาเข้าสู่ระบบก่อนใช้งาน"
login_manager.login_message_category = "error"


# ================================
#        Database (users.db)
# ================================

def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    conn = get_db()
    conn.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL
        )
    """)
    conn.commit()
    conn.close()


init_db()


class User(UserMixin):
    def __init__(self, id, username):
        self.id = str(id)
        self.username = username


@login_manager.user_loader
def load_user(user_id):
    conn = get_db()
    row = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
    conn.close()
    if row:
        return User(row["id"], row["username"])
    return None


# ================================
#   Per-user data (แยกไฟล์ตาม user id)
# ================================
# แต่ละคนมีไฟล์ของตัวเอง: data/user_<id>_data.json และ data/user_<id>_settings.json
# กัน username ที่มีอักขระแปลก ๆ หลุดเข้าไปเป็นชื่อไฟล์ โดยอิงจาก id (ตัวเลข) แทน username เสมอ

def user_data_path(user_id):
    return DATA_DIR / f"user_{user_id}_data.json"


def user_settings_path(user_id):
    return DATA_DIR / f"user_{user_id}_settings.json"


def load_user_data(user_id):
    try:
        with open(user_data_path(user_id), "r", encoding="utf-8") as file:
            return json.load(file)
    except (FileNotFoundError, json.JSONDecodeError):
        return []


def save_user_data(user_id, data):
    with open(user_data_path(user_id), "w", encoding="utf-8") as file:
        json.dump(data, file, indent=4, ensure_ascii=False)


def load_user_settings(user_id):
    try:
        with open(user_settings_path(user_id), "r", encoding="utf-8") as file:
            loaded = json.load(file)
            merged = DEFAULT_SETTINGS.copy()
            merged.update(loaded)
            return merged
    except (FileNotFoundError, json.JSONDecodeError):
        return DEFAULT_SETTINGS.copy()


def save_user_settings(user_id, settings):
    with open(user_settings_path(user_id), "w", encoding="utf-8") as file:
        json.dump(settings, file, indent=4, ensure_ascii=False)


# ================================
#         Auth routes
# ================================

@app.route("/register", methods=["GET", "POST"])
def register():
    if current_user.is_authenticated:
        return redirect(url_for("home"))

    if request.method == "POST":
        username = (request.form.get("username") or "").strip()
        password = request.form.get("password") or ""
        confirm = request.form.get("confirm_password") or ""

        error = None
        if not username or " " in username:
            error = "กรุณากรอกชื่อผู้ใช้ (ห้ามมีเว้นวรรค)"
        elif len(password) < 4:
            error = "รหัสผ่านต้องมีอย่างน้อย 4 ตัวอักษร"
        elif password != confirm:
            error = "รหัสผ่านทั้งสองช่องไม่ตรงกัน"

        if error is None:
            conn = get_db()
            existing = conn.execute(
                "SELECT id FROM users WHERE username = ?", (username,)
            ).fetchone()
            if existing:
                error = "มีชื่อผู้ใช้นี้อยู่แล้ว"
            else:
                password_hash = generate_password_hash(password)
                conn.execute(
                    "INSERT INTO users (username, password_hash) VALUES (?, ?)",
                    (username, password_hash),
                )
                conn.commit()
                conn.close()
                flash("สมัครสมาชิกสำเร็จ กรุณาเข้าสู่ระบบ", "success")
                return redirect(url_for("login"))
            conn.close()

        flash(error, "error")

    return render_template("register.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return redirect(url_for("home"))

    if request.method == "POST":
        username = (request.form.get("username") or "").strip()
        password = request.form.get("password") or ""

        conn = get_db()
        row = conn.execute(
            "SELECT * FROM users WHERE username = ?", (username,)
        ).fetchone()
        conn.close()

        if row and check_password_hash(row["password_hash"], password):
            login_user(User(row["id"], row["username"]))
            return redirect(url_for("home"))

        flash("ชื่อผู้ใช้หรือรหัสผ่านไม่ถูกต้อง", "error")

    return render_template("login.html")


@app.route("/logout")
@login_required
def logout():
    logout_user()
    return redirect(url_for("login"))


# ================================
#              GUI
# ================================

@app.route("/", methods=["GET"])
@login_required
def home():
    data = load_user_data(current_user.id)
    settings = load_user_settings(current_user.id)

    current_subject_name = request.args.get("selected_subject")

    current_subject = None
    if data:
        if current_subject_name:
            current_subject = next(
                (s for s in data if s["subject"] == current_subject_name), data[0]
            )
        else:
            current_subject = data[0]

    total_tasks = 0
    done_tasks = 0
    pending_tasks = 0
    progress_percent = 0

    if current_subject:
        total_tasks = len(current_subject["task"])
        done_tasks = sum(1 for t in current_subject["task"] if t["done"])
        pending_tasks = total_tasks - done_tasks
        if total_tasks > 0:
            progress_percent = int((done_tasks / total_tasks) * 100)

    return render_template(
        "index.html",
        data=data,
        current_subject=current_subject,
        total_tasks=total_tasks,
        done_tasks=done_tasks,
        pending_tasks=pending_tasks,
        progress_percent=progress_percent,
        settings=settings,
    )


@app.route("/settings", methods=["POST"])
@login_required
def update_settings():
    settings = load_user_settings(current_user.id)

    days = request.form.get("notify_days_before", type=int)
    if days in (1, 2, 3):
        settings["notify_days_before"] = days
        save_user_settings(current_user.id, settings)

    redirect_subject = request.form.get("selected_subject", "")
    return redirect(url_for("home", selected_subject=redirect_subject))


@app.route("/action", methods=["POST"])
@login_required
def handle_action():
    data = load_user_data(current_user.id)

    action = request.form.get("action")
    subject_name = request.form.get("subject_name")
    task_name = request.form.get("task_name")

    redirect_subject = subject_name

    if action == "add_subject":
        new_sub = request.form.get("new_subject_name")
        if new_sub and " " not in new_sub:
            if not any(s["subject"] == new_sub for s in data):
                data.append({"subject": new_sub, "task": []})
                redirect_subject = new_sub

    elif action == "delete_subject":
        for s in data:
            if s["subject"] == subject_name:
                data.remove(s)
                redirect_subject = ""
                break

    elif action == "add_task":
        due_date = request.form.get("due_date", "")
        if task_name:
            for s in data:
                if s["subject"] == subject_name:
                    s["task"].append({"name": task_name, "done": False, "due": due_date})
                    break

    elif action == "delete_task":
        for s in data:
            if s["subject"] == subject_name:
                s["task"] = [t for t in s["task"] if t["name"] != task_name]
                break

    elif action == "edit_task":
        new_task_name = request.form.get("new_task_name")
        new_due_date = request.form.get("new_due_date", "")
        for s in data:
            if s["subject"] == subject_name:
                for t in s["task"]:
                    if t["name"] == task_name:
                        if new_task_name:
                            t["name"] = new_task_name
                        t["due"] = new_due_date
                        break
                break

    elif action == "toggle_task":
        for s in data:
            if s["subject"] == subject_name:
                for t in s["task"]:
                    if t["name"] == task_name:
                        t["done"] = not t["done"]
                        break

    save_user_data(current_user.id, data)
    return redirect(url_for("home", selected_subject=redirect_subject))


if __name__ == "__main__":
    # debug=True ใช้ได้เฉพาะตอนพัฒนาในเครื่องเท่านั้น ห้ามใช้ตอน deploy จริง
    app.run(debug=True)
