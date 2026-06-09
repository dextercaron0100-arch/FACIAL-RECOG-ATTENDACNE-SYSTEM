# Face Attendance System

Python + FastAPI face-recognition attendance system with an admin web dashboard.

---

## Quick Start

### 1. Install Dependencies

> **Windows tip:** `dlib` (required by `face_recognition`) needs Visual Studio Build Tools.
> The easiest path on Windows is to install a pre-built wheel:
> ```
> pip install cmake
> pip install dlib-bin        # unofficial pre-built wheel for Windows
> pip install face-recognition
> ```
> Or switch to **InsightFace** (see `requirements.txt` Option B — no compiler needed).

```bash
pip install -r requirements.txt
```

### 2. Set Up PostgreSQL

Create the database:
```sql
CREATE DATABASE face_attendance;
```

### 3. Configure Environment

```bash
copy .env.example .env
# Edit .env with your DATABASE_URL and a strong SECRET_KEY
```

### 4. Run the App

```bash
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

Open **http://localhost:8000**

Default admin: `admin` / `admin123` — **change this immediately!**

---

## Docker (Linux recommended for camera access)

```bash
docker-compose up --build
```

---

## Project Structure

```
face-attendance-system/
├── app/
│   ├── main.py          ← FastAPI app, startup, dashboard route
│   ├── config.py        ← Settings (from .env)
│   ├── database.py      ← SQLAlchemy engine + session
│   └── security.py      ← JWT auth, password hashing
├── models/              ← SQLAlchemy ORM models
│   ├── admin.py
│   ├── user.py          ← User, Department, Shift
│   ├── face_profile.py  ← Stores face embeddings (binary)
│   ├── attendance.py    ← AttendanceLog
│   ├── device.py
│   └── audit_log.py
├── modules/
│   ├── auth/            ← Login, logout, token
│   ├── users/           ← CRUD employees
│   ├── face_recognition/
│   │   ├── camera.py    ← Thread-safe MJPEG camera stream
│   │   ├── detector.py  ← Face location detection
│   │   ├── encoder.py   ← 128-d embedding generation
│   │   ├── matcher.py   ← Compare embeddings + index
│   │   ├── liveness.py  ← Laplacian texture anti-spoofing
│   │   └── service.py   ← Enrollment + recognition orchestration
│   ├── attendance/      ← Time-in/out logic, duplicate prevention
│   ├── devices/         ← Camera device management
│   ├── reports/         ← Excel export (pandas + openpyxl)
│   └── audit_logs/      ← Admin action tracking
├── templates/           ← Jinja2 HTML (Tailwind CSS via CDN)
├── static/              ← CSS, JS
├── uploads/faces/       ← Saved face crop images
└── logs/                ← App log files
```

---

## System Flow

```
Camera (OpenCV)
    │
    ▼
Face Detection (face_recognition HOG/CNN)
    │
    ▼
Liveness Check (Laplacian variance — rejects flat photos)
    │
    ▼
Face Embedding (128-d dlib descriptor)
    │
    ▼
Matcher (L2 distance against in-memory index, tolerance 0.55)
    │
    ├── No match → show "Unknown" on scan page
    │
    └── Match found
            │
            ▼
        Duplicate check (30-second cooldown + 1-hour time-out rule)
            │
            ▼
        Record attendance (time_in or time_out)
            │
            ▼
        WebSocket → Admin dashboard updates live
```

---

## Key Features

| Feature | Location |
|---|---|
| Admin login (JWT cookie) | `modules/auth/` |
| Add/edit/delete employees | `modules/users/` |
| Face enrollment via webcam | `templates/employees/enroll.html` |
| Live scan page (MJPEG + WebSocket) | `templates/face/scan.html` |
| Automatic time-in / time-out | `modules/attendance/service.py` |
| Duplicate scan prevention | `attendance/service.py` — 30s cooldown + 60min rule |
| Late status calculation | `_calculate_status()` per shift definition |
| Manual attendance correction | `modules/attendance/router.py` → modal form |
| Excel export | `modules/reports/service.py` |
| Camera ping / status | `modules/devices/` |
| Liveness detection | `modules/face_recognition/liveness.py` |
| Audit log | `modules/audit_logs/service.py` |

---

## Switching to InsightFace (Recommended for Windows)

1. Comment out `face-recognition` in `requirements.txt`, uncomment `insightface + onnxruntime`
2. In `modules/face_recognition/encoder.py`, replace `face_recognition.face_encodings()` with InsightFace's `app.get()` embedding
3. In `modules/face_recognition/detector.py`, replace `face_recognition.face_locations()` with InsightFace detection
4. Update `matcher.py` — InsightFace uses cosine similarity instead of L2; adjust threshold accordingly

---

## Default Credentials

| User | Username | Password |
|------|----------|----------|
| Admin | `admin` | `admin123` |

Change the password from **Audit Logs → admin profile** after first login.

---

## MVP Development Phases

| Phase | Scope |
|---|---|
| **Phase 1** | DB setup, admin auth, employee CRUD, face enrollment |
| **Phase 2** | Live camera scan, face recognition, attendance recording |
| **Phase 3** | Late calculation, manual corrections, audit logs |
| **Phase 4** | Excel reports, camera device management, dashboard stats |
| **Phase 5** | InsightFace upgrade, liveness improvement, multi-camera |
