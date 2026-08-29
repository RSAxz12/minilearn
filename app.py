"""
MiniLearn - A lightweight e-learning platform prototype.

This is a local, self-contained prototype of a cloud-based e-learning
platform. It demonstrates the core application logic (user auth, course
management, enrollment, and content delivery) that would sit behind a
cloud deployment such as:
    - AWS EC2   -> hosts this Flask application
    - AWS RDS   -> replaces the local SQLite database
    - AWS S3    -> replaces the local `uploads/` folder for course files

Run locally with: python app.py
"""

import os
import sqlite3
from functools import wraps

from flask import Flask, g, render_template, request, redirect, url_for, session, flash, send_from_directory
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATABASE = os.path.join(BASE_DIR, "minilearn.db")
UPLOAD_FOLDER = os.path.join(BASE_DIR, "uploads")
ALLOWED_EXTENSIONS = {"pdf", "png", "jpg", "jpeg", "txt", "mp4", "pptx", "docx"}

app = Flask(__name__)
app.config["SECRET_KEY"] = "dev-secret-key-change-in-production"
app.config["UPLOAD_FOLDER"] = UPLOAD_FOLDER
os.makedirs(UPLOAD_FOLDER, exist_ok=True)


# ---------------------------------------------------------------------------
# Database helpers
# ---------------------------------------------------------------------------
def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(DATABASE)
        g.db.row_factory = sqlite3.Row
    return g.db


@app.teardown_appcontext
def close_db(exception=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db():
    db = sqlite3.connect(DATABASE)
    db.executescript(
        """
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            email TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            role TEXT NOT NULL DEFAULT 'student'
        );

        CREATE TABLE IF NOT EXISTS courses (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            description TEXT,
            instructor_id INTEGER NOT NULL,
            FOREIGN KEY (instructor_id) REFERENCES users (id)
        );

        CREATE TABLE IF NOT EXISTS enrollments (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            course_id INTEGER NOT NULL,
            UNIQUE(user_id, course_id),
            FOREIGN KEY (user_id) REFERENCES users (id),
            FOREIGN KEY (course_id) REFERENCES courses (id)
        );

        CREATE TABLE IF NOT EXISTS materials (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            course_id INTEGER NOT NULL,
            filename TEXT NOT NULL,
            original_name TEXT NOT NULL,
            FOREIGN KEY (course_id) REFERENCES courses (id)
        );
        """
    )
    db.commit()
    db.close()


def allowed_file(filename):
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS


# ---------------------------------------------------------------------------
# Auth helpers
# ---------------------------------------------------------------------------
def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if "user_id" not in session:
            flash("الرجاء تسجيل الدخول أولاً / Please log in first.", "error")
            return redirect(url_for("login"))
        return view(*args, **kwargs)
    return wrapped


def instructor_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if session.get("role") != "instructor":
            flash("هذه الصفحة للمدرّسين فقط / Instructors only.", "error")
            return redirect(url_for("dashboard"))
        return view(*args, **kwargs)
    return wrapped


@app.context_processor
def inject_user():
    return {"current_user": session.get("name"), "current_role": session.get("role")}


# ---------------------------------------------------------------------------
# Routes: Auth
# ---------------------------------------------------------------------------
@app.route("/")
def index():
    if "user_id" in session:
        return redirect(url_for("dashboard"))
    return redirect(url_for("login"))


@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        name = request.form["name"].strip()
        email = request.form["email"].strip().lower()
        password = request.form["password"]
        role = request.form.get("role", "student")

        if not name or not email or not password:
            flash("الرجاء تعبئة جميع الحقول / Please fill in all fields.", "error")
            return redirect(url_for("register"))

        db = get_db()
        try:
            db.execute(
                "INSERT INTO users (name, email, password_hash, role) VALUES (?, ?, ?, ?)",
                (name, email, generate_password_hash(password), role),
            )
            db.commit()
        except sqlite3.IntegrityError:
            flash("هذا البريد الإلكتروني مسجل مسبقاً / Email already registered.", "error")
            return redirect(url_for("register"))

        flash("تم إنشاء الحساب بنجاح، سجل الدخول الآن / Account created, please log in.", "success")
        return redirect(url_for("login"))

    return render_template("register.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form["email"].strip().lower()
        password = request.form["password"]

        db = get_db()
        user = db.execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()

        if user is None or not check_password_hash(user["password_hash"], password):
            flash("بريد إلكتروني أو كلمة مرور غير صحيحة / Invalid email or password.", "error")
            return redirect(url_for("login"))

        session.clear()
        session["user_id"] = user["id"]
        session["name"] = user["name"]
        session["role"] = user["role"]
        return redirect(url_for("dashboard"))

    return render_template("login.html")


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))


# ---------------------------------------------------------------------------
# Routes: Dashboard & Courses
# ---------------------------------------------------------------------------
@app.route("/dashboard")
@login_required
def dashboard():
    db = get_db()
    all_courses = db.execute(
        "SELECT courses.*, users.name AS instructor_name FROM courses "
        "JOIN users ON courses.instructor_id = users.id ORDER BY courses.id DESC"
    ).fetchall()

    enrolled_ids = set()
    if session.get("role") == "student":
        rows = db.execute(
            "SELECT course_id FROM enrollments WHERE user_id = ?", (session["user_id"],)
        ).fetchall()
        enrolled_ids = {r["course_id"] for r in rows}

    return render_template("dashboard.html", courses=all_courses, enrolled_ids=enrolled_ids)


@app.route("/courses/<int:course_id>")
@login_required
def course_detail(course_id):
    db = get_db()
    course = db.execute(
        "SELECT courses.*, users.name AS instructor_name FROM courses "
        "JOIN users ON courses.instructor_id = users.id WHERE courses.id = ?",
        (course_id,),
    ).fetchone()

    if course is None:
        flash("الدورة غير موجودة / Course not found.", "error")
        return redirect(url_for("dashboard"))

    is_enrolled = db.execute(
        "SELECT 1 FROM enrollments WHERE user_id = ? AND course_id = ?",
        (session["user_id"], course_id),
    ).fetchone()

    materials = db.execute(
        "SELECT * FROM materials WHERE course_id = ?", (course_id,)
    ).fetchall()

    can_view_materials = is_enrolled or session.get("role") == "instructor"

    return render_template(
        "course_detail.html",
        course=course,
        is_enrolled=bool(is_enrolled),
        materials=materials,
        can_view_materials=can_view_materials,
    )


@app.route("/courses/<int:course_id>/enroll", methods=["POST"])
@login_required
def enroll(course_id):
    db = get_db()
    try:
        db.execute(
            "INSERT INTO enrollments (user_id, course_id) VALUES (?, ?)",
            (session["user_id"], course_id),
        )
        db.commit()
        flash("تم التسجيل في الدورة بنجاح / Enrolled successfully.", "success")
    except sqlite3.IntegrityError:
        flash("أنت مسجل بالفعل في هذه الدورة / Already enrolled.", "error")
    return redirect(url_for("course_detail", course_id=course_id))


@app.route("/courses/add", methods=["GET", "POST"])
@login_required
@instructor_required
def add_course():
    if request.method == "POST":
        title = request.form["title"].strip()
        description = request.form["description"].strip()

        db = get_db()
        db.execute(
            "INSERT INTO courses (title, description, instructor_id) VALUES (?, ?, ?)",
            (title, description, session["user_id"]),
        )
        db.commit()
        flash("تمت إضافة الدورة / Course added.", "success")
        return redirect(url_for("dashboard"))

    return render_template("add_course.html")


@app.route("/courses/<int:course_id>/upload", methods=["POST"])
@login_required
@instructor_required
def upload_material(course_id):
    file = request.files.get("file")
    if not file or file.filename == "":
        flash("الرجاء اختيار ملف / Please choose a file.", "error")
        return redirect(url_for("course_detail", course_id=course_id))

    if not allowed_file(file.filename):
        flash("نوع الملف غير مدعوم / File type not allowed.", "error")
        return redirect(url_for("course_detail", course_id=course_id))

    original_name = file.filename
    safe_name = secure_filename(f"{course_id}_{original_name}")
    file.save(os.path.join(app.config["UPLOAD_FOLDER"], safe_name))

    db = get_db()
    db.execute(
        "INSERT INTO materials (course_id, filename, original_name) VALUES (?, ?, ?)",
        (course_id, safe_name, original_name),
    )
    db.commit()

    flash("تم رفع الملف بنجاح / File uploaded.", "success")
    return redirect(url_for("course_detail", course_id=course_id))


@app.route("/uploads/<path:filename>")
@login_required
def download_material(filename):
    # In the AWS-hosted version, this route would instead redirect to a
    # pre-signed S3 URL rather than serving the file from local disk.
    return send_from_directory(app.config["UPLOAD_FOLDER"], filename)


if __name__ == "__main__":
    if not os.path.exists(DATABASE):
        init_db()
    app.run(debug=True, host="0.0.0.0", port=5000)
