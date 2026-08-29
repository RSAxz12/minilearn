# MiniLearn — Cloud-Ready E-Learning Platform (Local Prototype)

A small, fully working e-learning platform built with **Python (Flask)**, **SQLite**, and **HTML/CSS**. It supports user authentication, course creation, student enrollment, and content (file) delivery.

This is a **local prototype**, built to demonstrate real application logic. It is designed so it can be migrated to a cloud deployment on AWS with minimal changes:

| Local (this prototype) | Cloud target (AWS) |
|---|---|
| Flask dev server | **AWS EC2** (or Elastic Beanstalk) |
| SQLite (`minilearn.db`) | **AWS RDS** (PostgreSQL/MySQL) |
| Local `uploads/` folder | **AWS S3** (with pre-signed URLs) |
| Flask sessions | **AWS Cognito / IAM** for auth (future) |

> هذا مشروع حقيقي وبسيط بُني محلياً بلغة Python (Flask) وقاعدة بيانات SQLite، يوضح المنطق الفعلي لمنصة تعليمية: تسجيل مستخدمين، إنشاء دورات، تسجيل الطلاب، ورفع/عرض المحتوى. تم تصميمه بحيث يسهل نقله لاحقاً إلى بنية سحابية على AWS (EC2 للاستضافة، RDS لقاعدة البيانات، S3 لتخزين الملفات).

## Features

- User registration & login (students and instructors), passwords hashed with `werkzeug.security`.
- Instructors can create courses and upload course materials.
- Students can browse courses, enroll, and access materials only after enrolling (basic access control).
- Course files are stored on disk today, behind a `download_material` route — the exact place you'd later swap in a pre-signed S3 URL instead of `send_from_directory`.

## Tech stack

Python, Flask, SQLite, HTML, CSS, Jinja2 templates.

## Running it locally

```bash
python -m venv venv
source venv/bin/activate      # Windows: venv\Scripts\activate
pip install -r requirements.txt
python app.py
```

Then open **http://localhost:5000** in your browser.

1. Register as an **instructor**, create a course.
2. Log out, register as a **student**, enroll in the course.
3. Log back in as the instructor and upload a file to the course — the student will now see and be able to download it.

## Project structure

```
minilearn/
├── app.py                 # Flask app: routes, auth, DB logic
├── requirements.txt
├── templates/              # Jinja2 HTML templates
│   ├── base.html
│   ├── login.html
│   ├── register.html
│   ├── dashboard.html
│   ├── course_detail.html
│   └── add_course.html
├── static/
│   └── style.css
└── uploads/                 # Course material storage (local stand-in for S3)
```

## What I'd change for a production/cloud version

- Replace SQLite with AWS RDS and use SQLAlchemy for the ORM layer.
- Replace local file storage with AWS S3, generating pre-signed URLs for downloads instead of serving files directly.
- Add environment-based config (no hard-coded `SECRET_KEY`).
- Deploy behind Gunicorn + Nginx on an EC2 instance (or containerize with Docker for ECS).

## Status

Built as a personal project to practice full-stack development and to validate the architecture I studied for the AWS Cloud Practitioner Essentials certification.
