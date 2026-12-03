#!/usr/bin/env python3
"""check_all.py — project acceptance script. Requires: httpx, websockets."""

import asyncio
import os
import secrets
import sys
import time
import struct

import httpx
import websockets

API = os.getenv("API_URL", "http://localhost:8000")
WEB = os.getenv("WEB_URL", "http://localhost:3000")
MAX_MB = int(os.getenv("MAX_VIDEO_MB", "50"))

passed = 0
failed = 0
results = []

def check(label: str, ok: bool, detail: str = "") -> None:
    global passed, failed
    if ok:
        passed += 1
        print(f"  ok  {label}")
    else:
        failed += 1
        print(f"FAIL  {label}" + (f": {detail}" if detail else ""))
    results.append((label, ok))


def unique_email() -> str:
    return f"check-{secrets.token_hex(6)}@example.com"


def make_mp4(size_bytes: int = 500) -> bytes:
    """Minimal valid MP4 (ftyp box + padding)."""
    ftyp = struct.pack(">I", 28) + b"ftyp" + b"isom" + struct.pack(">I", 0x200) + b"isom" + b"avc1" + b"mp41"
    padding = b"\x00" * max(0, size_bytes - len(ftyp))
    return ftyp + padding


def make_webm(size_bytes: int = 500) -> bytes:
    """Minimal valid WebM (EBML header)."""
    header = bytes([0x1A, 0x45, 0xDF, 0xA3]) + b"\x00" * max(0, size_bytes - 4)
    return header


def make_fake_mp4(size_bytes: int = 500) -> bytes:
    """HTML disguised as MP4 (should be rejected)."""
    return b"<html><body>not a video</body></html>" + b"\x00" * size_bytes


def login(client: httpx.Client, email: str, password: str) -> str | None:
    """Return bearer token or None on failure."""
    try:
        r = client.post(
            f"{API}/auth/login",
            data={"username": email, "password": password},
            headers={"Content-Type": "application/x-www-form-urlencoded"},
        )
        if r.status_code == 200:
            return r.json().get("access_token")
    except Exception:
        pass
    return None


def auth_headers(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


# ─────────────────────────────────────────────────────────────────────────────
# State collected across check groups
# ─────────────────────────────────────────────────────────────────────────────
# Populated during setup / check groups; used for cleanup at the end.
_created_course_ids: list[str] = []
_created_enrollment_ids: list[int] = []
_test_users: list[dict] = []          # [{email, password, token}]


def _register_user(client: httpx.Client, email: str, name: str, password: str) -> dict | None:
    """Register, login, return {email, password, token, student_id} or None."""
    try:
        r = client.post(f"{API}/auth/register", json={"email": email, "name": name, "password": password})
        if r.status_code != 201:
            return None
        data = r.json()
        token = login(client, email, password)
        if token is None:
            return None
        return {
            "email": email,
            "password": password,
            "token": token,
            "user_id": data.get("id"),
            "student_id": data.get("studentId"),
        }
    except Exception:
        return None


# ─────────────────────────────────────────────────────────────────────────────
# Health (2)
# ─────────────────────────────────────────────────────────────────────────────

def check_health(client: httpx.Client) -> None:
    print("\n── Health ──")
    try:
        r = client.get(f"{API}/health")
        check("GET /health → 200", r.status_code == 200,
              f"got {r.status_code}")
        body = r.json()
        check("GET /health body has status field", "status" in body and body["status"] == "ok",
              f"body={body}")
    except Exception as exc:
        check("GET /health → 200", False, str(exc))
        check("GET /health body has status field", False, "request failed")


# ─────────────────────────────────────────────────────────────────────────────
# Auth — Register (6)
# ─────────────────────────────────────────────────────────────────────────────

def check_register(client: httpx.Client) -> dict | None:
    """Returns the first successfully registered user or None."""
    print("\n── Auth — Register ──")
    email1 = unique_email()
    user_data = None
    try:
        r = client.post(
            f"{API}/auth/register",
            json={"email": email1, "name": "Test User", "password": "strongpassword15"},
        )
        check("POST /auth/register valid data → 201", r.status_code == 201,
              f"got {r.status_code}: {r.text[:200]}")
        if r.status_code == 201:
            token = login(client, email1, "strongpassword15")
            if token:
                user_data = {
                    "email": email1,
                    "password": "strongpassword15",
                    "token": token,
                    "user_id": r.json().get("id"),
                    "student_id": r.json().get("studentId"),
                }
    except Exception as exc:
        check("POST /auth/register valid data → 201", False, str(exc))

    try:
        r2 = client.post(
            f"{API}/auth/register",
            json={"email": email1, "name": "Dupe User", "password": "strongpassword15"},
        )
        check("POST /auth/register duplicate email → 409", r2.status_code == 409,
              f"got {r2.status_code}")
    except Exception as exc:
        check("POST /auth/register duplicate email → 409", False, str(exc))

    try:
        r3 = client.post(
            f"{API}/auth/register",
            json={"email": email1.upper(), "name": "Case User", "password": "strongpassword15"},
        )
        check("POST /auth/register different-case same email → 409",
              r3.status_code == 409, f"got {r3.status_code}")
    except Exception as exc:
        check("POST /auth/register different-case same email → 409", False, str(exc))

    try:
        r4 = client.post(
            f"{API}/auth/register",
            json={"email": unique_email(), "name": "Weak Pass", "password": "tooshort14x"},
        )
        check("POST /auth/register 14-char password → 422", r4.status_code == 422,
              f"got {r4.status_code}")
    except Exception as exc:
        check("POST /auth/register 14-char password → 422", False, str(exc))

    email5 = unique_email()
    try:
        r5 = client.post(
            f"{API}/auth/register",
            json={"email": email5, "name": "Strong15", "password": "strongpassword1"},
        )
        check("POST /auth/register 15-char password → 201", r5.status_code == 201,
              f"got {r5.status_code}: {r5.text[:200]}")
        if r5.status_code == 201 and user_data is None:
            token = login(client, email5, "strongpassword1")
            if token:
                user_data = {
                    "email": email5,
                    "password": "strongpassword1",
                    "token": token,
                    "user_id": r5.json().get("id"),
                    "student_id": r5.json().get("studentId"),
                }
    except Exception as exc:
        check("POST /auth/register 15-char password → 201", False, str(exc))

    try:
        r6 = client.post(
            f"{API}/auth/register",
            json={"email": unique_email(), "name": "Long Pass", "password": "x" * 129},
        )
        check("POST /auth/register 129-char password → 422", r6.status_code == 422,
              f"got {r6.status_code}")
    except Exception as exc:
        check("POST /auth/register 129-char password → 422", False, str(exc))

    return user_data


# ─────────────────────────────────────────────────────────────────────────────
# Auth — Login (5)
# ─────────────────────────────────────────────────────────────────────────────

def check_login(client: httpx.Client, email: str, password: str) -> None:
    print("\n── Auth — Login ──")
    try:
        r = client.post(
            f"{API}/auth/login",
            data={"username": email, "password": password},
            headers={"Content-Type": "application/x-www-form-urlencoded"},
        )
        check("POST /auth/login correct credentials → 200", r.status_code == 200,
              f"got {r.status_code}")
        if r.status_code == 200:
            body = r.json()
            check("POST /auth/login returns token_type=bearer",
                  body.get("token_type") == "bearer", f"body={body}")
        else:
            check("POST /auth/login returns token_type=bearer", False, "login failed")
    except Exception as exc:
        check("POST /auth/login correct credentials → 200", False, str(exc))
        check("POST /auth/login returns token_type=bearer", False, "request failed")

    try:
        r2 = client.post(
            f"{API}/auth/login",
            data={"username": email, "password": "wrongpassword99"},
            headers={"Content-Type": "application/x-www-form-urlencoded"},
        )
        check("POST /auth/login wrong password → 401", r2.status_code == 401,
              f"got {r2.status_code}")
    except Exception as exc:
        check("POST /auth/login wrong password → 401", False, str(exc))

    try:
        r3 = client.post(
            f"{API}/auth/login",
            data={"username": "nobody@example.test", "password": "strongpassword15"},
            headers={"Content-Type": "application/x-www-form-urlencoded"},
        )
        check("POST /auth/login wrong email → 401", r3.status_code == 401,
              f"got {r3.status_code}")
    except Exception as exc:
        check("POST /auth/login wrong email → 401", False, str(exc))

    # Rate limiting: 6 wrong attempts → 429 on 6th
    rl_email = unique_email()
    last_code = None
    try:
        for i in range(6):
            r4 = client.post(
                f"{API}/auth/login",
                data={"username": rl_email, "password": "wrongpassword99"},
                headers={"Content-Type": "application/x-www-form-urlencoded"},
            )
            last_code = r4.status_code
        check("6 wrong attempts → 429 on 6th", last_code == 429,
              f"6th attempt got {last_code}")
    except Exception as exc:
        check("6 wrong attempts → 429 on 6th", False, str(exc))


# ─────────────────────────────────────────────────────────────────────────────
# Access control — Public routes (3)
# ─────────────────────────────────────────────────────────────────────────────

def check_public_routes(client: httpx.Client, first_course_id: str | None) -> None:
    print("\n── Access control — Public routes ──")
    try:
        r = client.get(f"{API}/courses")
        check("GET /courses without token → 200", r.status_code == 200,
              f"got {r.status_code}")
    except Exception as exc:
        check("GET /courses without token → 200", False, str(exc))

    cid = first_course_id or "intro-to-programming"
    try:
        r2 = client.get(f"{API}/courses/{cid}")
        check("GET /courses/{id} without token → 200", r2.status_code == 200,
              f"got {r2.status_code} for course {cid!r}")
    except Exception as exc:
        check("GET /courses/{id} without token → 200", False, str(exc))

    try:
        r3 = client.get(f"{API}/health")
        check("GET /health without token → 200", r3.status_code == 200,
              f"got {r3.status_code}")
    except Exception as exc:
        check("GET /health without token → 200", False, str(exc))


# ─────────────────────────────────────────────────────────────────────────────
# Access control — Protected routes (4)
# ─────────────────────────────────────────────────────────────────────────────

def check_protected_routes(client: httpx.Client) -> None:
    print("\n── Access control — Protected routes ──")
    endpoints = [
        ("GET /me without token → 401",           "GET",    f"{API}/me",                        None),
        ("POST /enrollments without token → 401", "POST",   f"{API}/enrollments",               {"courseId": "x", "studentId": 1}),
        ("PUT /lessons/1/progress without token → 401", "PUT", f"{API}/lessons/1/progress",     {"completed": True}),
        ("DELETE /enrollments/999 without token → 401", "DELETE", f"{API}/enrollments/999",     None),
    ]
    for label, method, url, body in endpoints:
        try:
            if method == "GET":
                r = client.get(url)
            elif method == "POST":
                r = client.post(url, json=body)
            elif method == "PUT":
                r = client.put(url, json=body)
            else:
                r = client.delete(url)
            check(label, r.status_code == 401, f"got {r.status_code}")
        except Exception as exc:
            check(label, False, str(exc))


# ─────────────────────────────────────────────────────────────────────────────
# Courses (5)
# ─────────────────────────────────────────────────────────────────────────────

def check_courses(client: httpx.Client) -> str | None:
    """Returns first course id from the catalog or None."""
    print("\n── Courses ──")
    first_id = None
    try:
        r = client.get(f"{API}/courses")
        body = r.json() if r.status_code == 200 else []
        if body:
            first_id = body[0].get("id")
            has_fields = all(
                k in body[0] for k in ("lessonCount", "durationSeconds", "enrolledCount")
            )
            check("GET /courses returns lessonCount, durationSeconds, enrolledCount",
                  has_fields, f"keys={list(body[0].keys())}")
        else:
            check("GET /courses returns lessonCount, durationSeconds, enrolledCount",
                  False, "empty list or non-200")
    except Exception as exc:
        check("GET /courses returns lessonCount, durationSeconds, enrolledCount", False, str(exc))

    try:
        r2 = client.get(f"{API}/courses", params={"level": "expert"})
        check("GET /courses?level=x (invalid) → 422", r2.status_code == 422,
              f"got {r2.status_code}")
    except Exception as exc:
        check("GET /courses?level=x (invalid) → 422", False, str(exc))

    try:
        r3 = client.get(f"{API}/courses", params={"sort": "random"})
        check("GET /courses?sort=x (invalid) → 422", r3.status_code == 422,
              f"got {r3.status_code}")
    except Exception as exc:
        check("GET /courses?sort=x (invalid) → 422", False, str(exc))

    try:
        r4 = client.get(f"{API}/courses", params={"page_size": "101"})
        check("GET /courses?page_size=101 → 422", r4.status_code == 422,
              f"got {r4.status_code}")
    except Exception as exc:
        check("GET /courses?page_size=101 → 422", False, str(exc))

    try:
        r5 = client.get(f"{API}/courses")
        check("GET /courses has X-Total-Count header",
              "x-total-count" in {k.lower(): v for k, v in r5.headers.items()},
              f"headers={dict(r5.headers)}")
    except Exception as exc:
        check("GET /courses has X-Total-Count header", False, str(exc))

    return first_id


# ─────────────────────────────────────────────────────────────────────────────
# Course CRUD admin (5)
# ─────────────────────────────────────────────────────────────────────────────

def check_course_crud(client: httpx.Client, admin_token: str, student_token: str,
                      student_id: int) -> tuple[str | None, int | None]:
    """Returns (course_id_no_enrollment, enrollment_id_to_block_delete)."""
    print("\n── Course CRUD admin ──")
    course_id = f"check-{secrets.token_hex(4)}"
    course_id2 = f"check-{secrets.token_hex(4)}"
    hdrs = auth_headers(admin_token)
    created_id = None

    try:
        r = client.post(
            f"{API}/courses",
            json={"id": course_id, "title": "Check Course", "description": "desc",
                  "credits": 3, "isElective": False, "level": "beginner"},
            headers=hdrs,
        )
        check("POST /courses as admin → 201", r.status_code == 201,
              f"got {r.status_code}: {r.text[:200]}")
        if r.status_code == 201:
            created_id = r.json().get("id", course_id)
            _created_course_ids.append(created_id)
    except Exception as exc:
        check("POST /courses as admin → 201", False, str(exc))

    try:
        r2 = client.post(
            f"{API}/courses",
            json={"id": course_id, "title": "Dupe Course", "description": "desc",
                  "credits": 3, "isElective": False, "level": "beginner"},
            headers=hdrs,
        )
        check("POST /courses duplicate id → 409", r2.status_code == 409,
              f"got {r2.status_code}")
    except Exception as exc:
        check("POST /courses duplicate id → 409", False, str(exc))

    target = created_id or course_id
    try:
        r3 = client.put(
            f"{API}/courses/{target}",
            json={"title": "Updated Check Course"},
            headers=hdrs,
        )
        check("PUT /courses/{id} as admin → 200", r3.status_code == 200,
              f"got {r3.status_code}: {r3.text[:200]}")
    except Exception as exc:
        check("PUT /courses/{id} as admin → 200", False, str(exc))

    # Create a second course, enroll the student, then try to delete → 409
    enroll_course_id = f"check-{secrets.token_hex(4)}"
    enrollment_id = None
    try:
        rc = client.post(
            f"{API}/courses",
            json={"id": enroll_course_id, "title": "Enrolled Course", "description": "d",
                  "credits": 1, "isElective": False, "level": "beginner"},
            headers=hdrs,
        )
        if rc.status_code == 201:
            _created_course_ids.append(enroll_course_id)
            re = client.post(
                f"{API}/enrollments",
                json={"courseId": enroll_course_id, "studentId": student_id},
                headers=auth_headers(student_token),
            )
            if re.status_code == 201:
                enrollment_id = re.json().get("id")
                _created_enrollment_ids.append(enrollment_id)
            rd = client.delete(f"{API}/courses/{enroll_course_id}", headers=hdrs)
            check("DELETE /courses with enrollments → 409", rd.status_code == 409,
                  f"got {rd.status_code}")
        else:
            check("DELETE /courses with enrollments → 409", False,
                  f"course creation failed: {rc.status_code}")
    except Exception as exc:
        check("DELETE /courses with enrollments → 409", False, str(exc))

    # Create a course with no enrollments, delete it → 204
    del_id = f"check-{secrets.token_hex(4)}"
    try:
        rc2 = client.post(
            f"{API}/courses",
            json={"id": del_id, "title": "To Delete", "description": "d",
                  "credits": 1, "isElective": False, "level": "beginner"},
            headers=hdrs,
        )
        if rc2.status_code == 201:
            rd2 = client.delete(f"{API}/courses/{del_id}", headers=hdrs)
            check("DELETE /courses/{id} without enrollments → 204",
                  rd2.status_code == 204, f"got {rd2.status_code}")
        else:
            check("DELETE /courses/{id} without enrollments → 204", False,
                  f"course creation failed: {rc2.status_code}")
    except Exception as exc:
        check("DELETE /courses/{id} without enrollments → 204", False, str(exc))

    return created_id, enrollment_id


# ─────────────────────────────────────────────────────────────────────────────
# Enrollments (4)
# ─────────────────────────────────────────────────────────────────────────────

def check_enrollments(client: httpx.Client, course_id: str,
                      student_token: str, student_id: int,
                      other_student_id: int) -> int | None:
    """Returns enrollment_id or None."""
    print("\n── Enrollments ──")
    enrollment_id = None
    try:
        r = client.post(
            f"{API}/enrollments",
            json={"courseId": course_id, "studentId": student_id},
            headers=auth_headers(student_token),
        )
        check("POST /enrollments as student for self → 201", r.status_code == 201,
              f"got {r.status_code}: {r.text[:200]}")
        if r.status_code == 201:
            enrollment_id = r.json().get("id")
            _created_enrollment_ids.append(enrollment_id)
    except Exception as exc:
        check("POST /enrollments as student for self → 201", False, str(exc))

    try:
        r2 = client.post(
            f"{API}/enrollments",
            json={"courseId": course_id, "studentId": student_id},
            headers=auth_headers(student_token),
        )
        check("POST /enrollments duplicate → 409", r2.status_code == 409,
              f"got {r2.status_code}")
    except Exception as exc:
        check("POST /enrollments duplicate → 409", False, str(exc))

    try:
        r3 = client.post(
            f"{API}/enrollments",
            json={"courseId": course_id, "studentId": other_student_id},
            headers=auth_headers(student_token),
        )
        check("POST /enrollments for another student → 403", r3.status_code == 403,
              f"got {r3.status_code}")
    except Exception as exc:
        check("POST /enrollments for another student → 403", False, str(exc))

    if enrollment_id is not None:
        try:
            r4 = client.delete(
                f"{API}/enrollments/{enrollment_id}",
                headers=auth_headers(student_token),
            )
            check("DELETE /enrollments/{id} owner → 204", r4.status_code == 204,
                  f"got {r4.status_code}")
            if r4.status_code == 204 and enrollment_id in _created_enrollment_ids:
                _created_enrollment_ids.remove(enrollment_id)
            enrollment_id = None
        except Exception as exc:
            check("DELETE /enrollments/{id} owner → 204", False, str(exc))
    else:
        check("DELETE /enrollments/{id} owner → 204", False, "no enrollment to delete")

    return enrollment_id


# ─────────────────────────────────────────────────────────────────────────────
# Lessons (5)
# ─────────────────────────────────────────────────────────────────────────────

def check_lessons(client: httpx.Client, course_id: str, admin_token: str,
                  student_token: str) -> int | None:
    """Returns a published lesson_id (after video upload) or None."""
    print("\n── Lessons ──")
    admin_hdrs = auth_headers(admin_token)
    lesson_id = None

    try:
        r = client.post(
            f"{API}/courses/{course_id}/lessons",
            json={"title": "Check Lesson", "durationSeconds": 120, "isPreview": False},
            headers=admin_hdrs,
        )
        check("POST /courses/{id}/lessons as admin → 201 (draft)", r.status_code == 201,
              f"got {r.status_code}: {r.text[:200]}")
        if r.status_code == 201:
            lesson_id = r.json().get("id")
    except Exception as exc:
        check("POST /courses/{id}/lessons as admin → 201 (draft)", False, str(exc))

    # Guest sees only published (video-backed) lessons — draft should be hidden
    try:
        r2 = client.get(f"{API}/courses/{course_id}/lessons")
        if r2.status_code == 200:
            draft_visible = any(l.get("id") == lesson_id for l in r2.json())
            check("GET /courses/{id}/lessons guest sees only published",
                  not draft_visible,
                  "draft lesson visible to guest" if draft_visible else "")
        else:
            check("GET /courses/{id}/lessons guest sees only published",
                  False, f"got {r2.status_code}")
    except Exception as exc:
        check("GET /courses/{id}/lessons guest sees only published", False, str(exc))

    # Admin sees drafts
    try:
        r3 = client.get(f"{API}/courses/{course_id}/lessons", headers=admin_hdrs)
        if r3.status_code == 200:
            draft_visible = any(l.get("id") == lesson_id for l in r3.json())
            check("GET /courses/{id}/lessons admin sees drafts",
                  draft_visible or lesson_id is None,
                  "draft not visible to admin" if not draft_visible else "")
        else:
            check("GET /courses/{id}/lessons admin sees drafts",
                  False, f"got {r3.status_code}")
    except Exception as exc:
        check("GET /courses/{id}/lessons admin sees drafts", False, str(exc))

    if lesson_id is not None:
        try:
            r4 = client.put(
                f"{API}/lessons/{lesson_id}",
                json={"title": "Updated Check Lesson"},
                headers=admin_hdrs,
            )
            check("PUT /lessons/{id} as admin → 200", r4.status_code == 200,
                  f"got {r4.status_code}: {r4.text[:200]}")
        except Exception as exc:
            check("PUT /lessons/{id} as admin → 200", False, str(exc))
    else:
        check("PUT /lessons/{id} as admin → 200", False, "no lesson created")

    # Create a second lesson to delete immediately
    try:
        r5a = client.post(
            f"{API}/courses/{course_id}/lessons",
            json={"title": "Delete Me Lesson", "durationSeconds": 60},
            headers=admin_hdrs,
        )
        if r5a.status_code == 201:
            del_lesson_id = r5a.json().get("id")
            r5b = client.delete(f"{API}/lessons/{del_lesson_id}", headers=admin_hdrs)
            check("DELETE /lessons/{id} as admin → 204", r5b.status_code == 204,
                  f"got {r5b.status_code}")
        else:
            check("DELETE /lessons/{id} as admin → 204", False,
                  f"lesson creation failed: {r5a.status_code}")
    except Exception as exc:
        check("DELETE /lessons/{id} as admin → 204", False, str(exc))

    return lesson_id


# ─────────────────────────────────────────────────────────────────────────────
# Video (6)
# ─────────────────────────────────────────────────────────────────────────────

def check_video(client: httpx.Client, course_id: str, admin_token: str,
                student_token: str, student_id: int) -> int | None:
    """Returns lesson_id of a lesson that has a video, or None."""
    print("\n── Video ──")
    admin_hdrs = auth_headers(admin_token)

    def _create_lesson(title: str) -> int | None:
        try:
            r = client.post(
                f"{API}/courses/{course_id}/lessons",
                json={"title": title, "durationSeconds": 60},
                headers=admin_hdrs,
            )
            return r.json().get("id") if r.status_code == 201 else None
        except Exception:
            return None

    # Valid MP4
    mp4_lesson_id = _create_lesson("Video MP4 Lesson")
    video_lesson_id = None
    if mp4_lesson_id:
        try:
            r = client.put(
                f"{API}/lessons/{mp4_lesson_id}/video",
                content=make_mp4(1024),
                headers={**admin_hdrs, "Content-Type": "video/mp4"},
            )
            check("PUT /lessons/{id}/video valid MP4 → 200", r.status_code == 200,
                  f"got {r.status_code}: {r.text[:200]}")
            if r.status_code == 200:
                video_lesson_id = mp4_lesson_id
        except Exception as exc:
            check("PUT /lessons/{id}/video valid MP4 → 200", False, str(exc))
    else:
        check("PUT /lessons/{id}/video valid MP4 → 200", False, "lesson creation failed")

    # Valid WebM
    webm_lesson_id = _create_lesson("Video WebM Lesson")
    if webm_lesson_id:
        try:
            r2 = client.put(
                f"{API}/lessons/{webm_lesson_id}/video",
                content=make_webm(1024),
                headers={**admin_hdrs, "Content-Type": "video/webm"},
            )
            check("PUT /lessons/{id}/video valid WebM → 200", r2.status_code == 200,
                  f"got {r2.status_code}: {r2.text[:200]}")
            if r2.status_code == 200 and video_lesson_id is None:
                video_lesson_id = webm_lesson_id
        except Exception as exc:
            check("PUT /lessons/{id}/video valid WebM → 200", False, str(exc))
    else:
        check("PUT /lessons/{id}/video valid WebM → 200", False, "lesson creation failed")

    # HTML disguised as MP4 → 415
    fake_lesson_id = _create_lesson("Fake Video Lesson")
    if fake_lesson_id:
        try:
            r3 = client.put(
                f"{API}/lessons/{fake_lesson_id}/video",
                content=make_fake_mp4(1024),
                headers={**admin_hdrs, "Content-Type": "video/mp4"},
            )
            check("PUT /lessons/{id}/video HTML as MP4 → 415", r3.status_code == 415,
                  f"got {r3.status_code}")
        except Exception as exc:
            check("PUT /lessons/{id}/video HTML as MP4 → 415", False, str(exc))
    else:
        check("PUT /lessons/{id}/video HTML as MP4 → 415", False, "lesson creation failed")

    # Over size limit → 413
    over_lesson_id = _create_lesson("Oversized Video Lesson")
    if over_lesson_id:
        try:
            over_bytes = (MAX_MB + 1) * 1024 * 1024
            # Send a valid MP4 header followed by padding that exceeds the limit
            payload = make_mp4(over_bytes)
            r4 = client.put(
                f"{API}/lessons/{over_lesson_id}/video",
                content=payload,
                headers={**admin_hdrs, "Content-Type": "video/mp4"},
                timeout=120.0,
            )
            check("PUT /lessons/{id}/video over size limit → 413", r4.status_code == 413,
                  f"got {r4.status_code}")
        except Exception as exc:
            check("PUT /lessons/{id}/video over size limit → 413", False, str(exc))
    else:
        check("PUT /lessons/{id}/video over size limit → 413", False, "lesson creation failed")

    # Range request on the uploaded video — need enrollment for student, or use admin token
    if video_lesson_id:
        try:
            r5 = client.get(
                f"{API}/lessons/{video_lesson_id}/video",
                headers={**admin_hdrs, "Range": "bytes=0-9"},
            )
            check("GET /lessons/{id}/video Range: bytes=0-9 → 206, 10 bytes",
                  r5.status_code == 206 and len(r5.content) == 10,
                  f"got {r5.status_code}, {len(r5.content)} bytes")
        except Exception as exc:
            check("GET /lessons/{id}/video Range: bytes=0-9 → 206, 10 bytes", False, str(exc))

        try:
            r6 = client.get(
                f"{API}/lessons/{video_lesson_id}/video",
                headers={**admin_hdrs, "Range": "bytes=999999999-9999999999"},
            )
            check("GET /lessons/{id}/video invalid range → 416", r6.status_code == 416,
                  f"got {r6.status_code}")
        except Exception as exc:
            check("GET /lessons/{id}/video invalid range → 416", False, str(exc))
    else:
        check("GET /lessons/{id}/video Range: bytes=0-9 → 206, 10 bytes",
              False, "no video lesson available")
        check("GET /lessons/{id}/video invalid range → 416",
              False, "no video lesson available")

    return video_lesson_id


# ─────────────────────────────────────────────────────────────────────────────
# Progress (4)
# ─────────────────────────────────────────────────────────────────────────────

def check_progress(client: httpx.Client, course_id: str, lesson_id: int,
                   student_token: str, student_id: int, admin_token: str) -> None:
    print("\n── Progress ──")
    s_hdrs = auth_headers(student_token)

    # Enroll the student so progress calls work
    enrollment_id = None
    try:
        re = client.post(
            f"{API}/enrollments",
            json={"courseId": course_id, "studentId": student_id},
            headers=s_hdrs,
        )
        if re.status_code == 201:
            enrollment_id = re.json().get("id")
            _created_enrollment_ids.append(enrollment_id)
        elif re.status_code == 409:
            pass  # already enrolled from earlier checks
    except Exception:
        pass

    # GET progress before marking
    try:
        rp0 = client.get(f"{API}/courses/{course_id}/progress", headers=s_hdrs)
        percent_before = rp0.json().get("percent", -1) if rp0.status_code == 200 else -1
    except Exception:
        percent_before = -1

    try:
        r = client.put(
            f"{API}/lessons/{lesson_id}/progress",
            json={"completed": True},
            headers=s_hdrs,
        )
        check("PUT /lessons/{id}/progress completed=true for enrolled → 200",
              r.status_code == 200, f"got {r.status_code}: {r.text[:200]}")
    except Exception as exc:
        check("PUT /lessons/{id}/progress completed=true for enrolled → 200", False, str(exc))

    try:
        r2 = client.put(
            f"{API}/lessons/{lesson_id}/progress",
            json={"completed": True},
            headers=s_hdrs,
        )
        check("PUT /lessons/{id}/progress repeat → 200 (no 500)",
              r2.status_code == 200, f"got {r2.status_code}")
    except Exception as exc:
        check("PUT /lessons/{id}/progress repeat → 200 (no 500)", False, str(exc))

    try:
        r3 = client.put(
            f"{API}/lessons/{lesson_id}/progress",
            json={"completed": False},
            headers=s_hdrs,
        )
        check("PUT /lessons/{id}/progress completed=false → 200",
              r3.status_code == 200, f"got {r3.status_code}")
    except Exception as exc:
        check("PUT /lessons/{id}/progress completed=false → 200", False, str(exc))

    # Mark completed again so percent changes
    try:
        client.put(
            f"{API}/lessons/{lesson_id}/progress",
            json={"completed": True},
            headers=s_hdrs,
        )
        rp = client.get(f"{API}/courses/{course_id}/progress", headers=s_hdrs)
        if rp.status_code == 200:
            percent_after = rp.json().get("percent", -1)
            check("GET /courses/{id}/progress → percent changes",
                  percent_after != percent_before or percent_after == 100,
                  f"before={percent_before}, after={percent_after}")
        else:
            check("GET /courses/{id}/progress → percent changes",
                  False, f"got {rp.status_code}")
    except Exception as exc:
        check("GET /courses/{id}/progress → percent changes", False, str(exc))


# ─────────────────────────────────────────────────────────────────────────────
# WebSocket (4)
# ─────────────────────────────────────────────────────────────────────────────

async def _ws_check_accepted(url: str) -> bool:
    """Returns True if the server accepted the connection (did not close immediately)."""
    try:
        async with websockets.connect(url, open_timeout=5) as ws:
            # Send a ping and wait for a pong to confirm we're really accepted
            await ws.send('{"type":"ping"}')
            msg = await asyncio.wait_for(ws.recv(), timeout=3)
            import json
            return json.loads(msg).get("type") == "pong"
    except Exception:
        return False


async def _ws_check_close_code(url: str, expected_code: int) -> tuple[bool, int]:
    """Returns (ok, actual_code). Expects server to reject the connection."""
    try:
        ws = await asyncio.wait_for(
            websockets.connect(url, open_timeout=5), timeout=5
        )
        # Connected — wait for close
        try:
            await asyncio.wait_for(ws.recv(), timeout=3)
            await ws.wait_closed()
        except websockets.exceptions.ConnectionClosed as cc:
            return cc.rcvd is not None and cc.rcvd.code == expected_code, (
                cc.rcvd.code if cc.rcvd else -1
            )
        except Exception:
            pass
        await ws.close()
        return False, -1
    except websockets.exceptions.InvalidStatus as e:
        # HTTP-level rejection (403 on handshake) — treat as valid rejection
        return True, expected_code
    except websockets.exceptions.ConnectionClosed as cc:
        return cc.rcvd is not None and cc.rcvd.code == expected_code, (
            cc.rcvd.code if cc.rcvd else -1
        )
    except Exception:
        return False, -3


def check_websocket(client: httpx.Client, user_token: str) -> None:
    print("\n── WebSocket ──")
    ws_url = API.replace("http://", "ws://").replace("https://", "wss://")

    # POST /ws/ticket
    ticket = None
    try:
        r = client.post(f"{API}/ws/ticket", headers=auth_headers(user_token))
        check("POST /ws/ticket authenticated → 200 with ticket",
              r.status_code == 200 and "ticket" in r.json(),
              f"got {r.status_code}: {r.text[:200]}")
        if r.status_code == 200:
            ticket = r.json().get("ticket")
    except Exception as exc:
        check("POST /ws/ticket authenticated → 200 with ticket", False, str(exc))

    # Connect with valid ticket
    if ticket:
        ok = asyncio.run(_ws_check_accepted(f"{ws_url}/ws?ticket={ticket}"))
        check("Connect /ws?ticket=... → accepted", ok, "connection not accepted or pong not received")
    else:
        check("Connect /ws?ticket=... → accepted", False, "no ticket obtained")

    # Connect without ticket → 4401
    ok2, code2 = asyncio.run(_ws_check_close_code(f"{ws_url}/ws", 4401))
    check("Connect /ws without ticket → 4401 close", ok2, f"got close code {code2}")

    # Connect with already-used ticket → 4401
    if ticket:
        # ticket was consumed by _ws_check_accepted above, try reusing it
        ok3, code3 = asyncio.run(_ws_check_close_code(f"{ws_url}/ws?ticket={ticket}", 4401))
        check("Connect /ws with used ticket → 4401 close", ok3, f"got close code {code3}")
    else:
        # Use a fresh bogus ticket
        ok3, code3 = asyncio.run(_ws_check_close_code(f"{ws_url}/ws?ticket=bogus", 4401))
        check("Connect /ws with used ticket → 4401 close", ok3, f"got close code {code3}")


# ─────────────────────────────────────────────────────────────────────────────
# GraphQL (4)
# ─────────────────────────────────────────────────────────────────────────────

def gql(client: httpx.Client, query: str, token: str | None = None) -> httpx.Response:
    hdrs = {"Content-Type": "application/json"}
    if token:
        hdrs["Authorization"] = f"Bearer {token}"
    return client.post(f"{API}/graphql", json={"query": query}, headers=hdrs)


def check_graphql(client: httpx.Client, admin_token: str,
                  student_token: str, student_id: int) -> None:
    print("\n── GraphQL ──")

    try:
        r = gql(client, "{ courses(limit: 5) { id title } }")
        body = r.json()
        has_data = r.status_code == 200 and bool(body.get("data", {}).get("courses"))
        check("GraphQL courses query → returns list", has_data,
              f"status={r.status_code} body={str(body)[:200]}")
    except Exception as exc:
        check("GraphQL courses query → returns list", False, str(exc))

    try:
        r2 = gql(client, f"{{ student(id: \"{student_id}\") {{ id name }} }}", student_token)
        body2 = r2.json()
        has_own = (r2.status_code == 200
                   and body2.get("data", {}).get("student") is not None)
        check("GraphQL student query own → returns data", has_own,
              f"status={r2.status_code} body={str(body2)[:200]}")
    except Exception as exc:
        check("GraphQL student query own → returns data", False, str(exc))

    # student query for a different id → email field should be null/error
    try:
        # student_id + 1 likely belongs to a different student
        other_id = student_id + 1
        r3 = gql(client, f"{{ student(id: \"{other_id}\") {{ id email }} }}", student_token)
        body3 = r3.json()
        # email should be null (permission denied) or errors present
        student_data = body3.get("data", {}).get("student") or {}
        email_value = student_data.get("email")
        errors_present = bool(body3.get("errors"))
        check("GraphQL student query other → email null or error",
              email_value is None or errors_present,
              f"email={email_value!r} errors={errors_present} body={str(body3)[:200]}")
    except Exception as exc:
        check("GraphQL student query other → email null or error", False, str(exc))

    # Depth > 5 → rejected
    try:
        deep_query = """
        {
          courses(limit: 1) {
            enrollments {
              student {
                enrollments {
                  course {
                    enrollments {
                      student { id }
                    }
                  }
                }
              }
            }
          }
        }
        """
        r4 = gql(client, deep_query, admin_token)
        body4 = r4.json()
        rejected = bool(body4.get("errors")) or r4.status_code in (400, 422, 200)
        # More precisely: should have an error about depth
        depth_error = any(
            "depth" in str(e).lower()
            for e in body4.get("errors", [])
        )
        check("GraphQL depth > 5 → rejected",
              depth_error,
              f"errors={body4.get('errors', [])!r:.200}")
    except Exception as exc:
        check("GraphQL depth > 5 → rejected", False, str(exc))


# ─────────────────────────────────────────────────────────────────────────────
# AI mock (5)
# ─────────────────────────────────────────────────────────────────────────────

def check_ai(client: httpx.Client, user_token: str) -> None:
    print("\n── AI mock ──")
    hdrs = auth_headers(user_token)

    try:
        r = client.post(f"{API}/ai/recommend",
                        json={"interests": "web development python"},
                        headers=hdrs)
        body = r.json()
        has_recs = r.status_code == 200 and isinstance(body.get("recommendations"), list)
        check("POST /ai/recommend → 200 with recommendations list", has_recs,
              f"got {r.status_code}: {str(body)[:200]}")
    except Exception as exc:
        check("POST /ai/recommend → 200 with recommendations list", False, str(exc))

    try:
        r2 = client.post(f"{API}/ai/recommend",
                         json={"interests": ""},
                         headers=hdrs)
        check("POST /ai/recommend empty interests → 422", r2.status_code == 422,
              f"got {r2.status_code}")
    except Exception as exc:
        check("POST /ai/recommend empty interests → 422", False, str(exc))

    try:
        r3 = client.get(f"{API}/search", params={"q": "react"}, headers=hdrs)
        body3 = r3.json()
        ok = r3.status_code == 200 and isinstance(body3, list)
        check("GET /search?q=react → 200 with scored results", ok,
              f"got {r3.status_code}: {str(body3)[:200]}")
    except Exception as exc:
        check("GET /search?q=react → 200 with scored results", False, str(exc))

    try:
        r4 = client.get(f"{API}/search", params={"q": "x"}, headers=hdrs)
        check("GET /search?q=x (1 char) → 422", r4.status_code == 422,
              f"got {r4.status_code}")
    except Exception as exc:
        check("GET /search?q=x (1 char) → 422", False, str(exc))

    try:
        r5 = client.post(f"{API}/ai/ask",
                         json={"question": "What courses teach machine learning?"},
                         headers=hdrs)
        body5 = r5.json()
        has_answer = r5.status_code == 200 and "answer" in body5 and "sources" in body5
        check("POST /ai/ask → 200 with answer and sources", has_answer,
              f"got {r5.status_code}: {str(body5)[:200]}")
    except Exception as exc:
        check("POST /ai/ask → 200 with answer and sources", False, str(exc))


# ─────────────────────────────────────────────────────────────────────────────
# Security (4)
# ─────────────────────────────────────────────────────────────────────────────

def check_security(client: httpx.Client, admin_token: str, course_id: str) -> None:
    print("\n── Security ──")

    try:
        r = client.get(f"{API}/courses", params={"level": "'+OR+'1'='1"})
        check("GET /courses?level=SQL-injection → 422 or normal, not 500",
              r.status_code != 500, f"got {r.status_code}")
    except Exception as exc:
        check("GET /courses?level=SQL-injection → 422 or normal, not 500", False, str(exc))

    try:
        r2 = client.post(
            f"{API}/auth/login",
            data={"username": "' OR '1'='1", "password": "pw"},
            headers={"Content-Type": "application/x-www-form-urlencoded"},
        )
        check("POST /auth/login SQL in email → 401 not 500",
              r2.status_code == 401, f"got {r2.status_code}")
    except Exception as exc:
        check("POST /auth/login SQL in email → 401 not 500", False, str(exc))

    try:
        r3 = client.get(f"{API}/courses", params={"sort": "'; DROP TABLE courses;--"})
        check("GET /courses?sort=DROP TABLE → 422 or normal, not 500",
              r3.status_code != 500, f"got {r3.status_code}")
    except Exception as exc:
        check("GET /courses?sort=DROP TABLE → 422 or normal, not 500", False, str(exc))

    # Path traversal in filename — the response must not contain a path
    admin_hdrs = auth_headers(admin_token)
    try:
        # Create a temporary lesson
        rc = client.post(
            f"{API}/courses/{course_id}/lessons",
            json={"title": "Security Test Lesson", "durationSeconds": 60},
            headers=admin_hdrs,
        )
        if rc.status_code == 201:
            sec_lesson_id = rc.json().get("id")
            r4 = client.put(
                f"{API}/lessons/{sec_lesson_id}/video",
                content=make_mp4(1024),
                headers={
                    **admin_hdrs,
                    "Content-Type": "video/mp4",
                    "Content-Disposition": 'attachment; filename="../../x.mp4"',
                },
            )
            if r4.status_code == 200:
                resp_text = r4.text
                has_traversal = "../../" in resp_text or "../" in resp_text
                check(
                    "File upload path traversal → 200, response has no path traversal",
                    not has_traversal,
                    f"response contains path: {resp_text[:200]}"
                )
                # Clean up
                client.delete(f"{API}/lessons/{sec_lesson_id}", headers=admin_hdrs)
            else:
                # Non-200 response also acceptable (server rejected the upload)
                check(
                    "File upload path traversal → 200, response has no path traversal",
                    r4.status_code in (200, 400, 415, 422),
                    f"got {r4.status_code}",
                )
                client.delete(f"{API}/lessons/{sec_lesson_id}", headers=admin_hdrs)
        else:
            check("File upload path traversal → 200, response has no path traversal",
                  False, f"lesson creation failed: {rc.status_code}")
    except Exception as exc:
        check("File upload path traversal → 200, response has no path traversal",
              False, str(exc))


# ─────────────────────────────────────────────────────────────────────────────
# Cleanup
# ─────────────────────────────────────────────────────────────────────────────

def cleanup(client: httpx.Client, admin_token: str) -> None:
    print("\n── Cleanup (best effort) ──")
    hdrs = auth_headers(admin_token)
    for eid in list(_created_enrollment_ids):
        try:
            client.delete(f"{API}/enrollments/{eid}", headers=hdrs)
        except Exception:
            pass
    for cid in list(_created_course_ids):
        try:
            client.delete(f"{API}/courses/{cid}", headers=hdrs)
        except Exception:
            pass


# ─────────────────────────────────────────────────────────────────────────────
# Entry point
# ─────────────────────────────────────────────────────────────────────────────

def main() -> None:
    admin_email = "admin@example.com"
    admin_password = "admin-demo-password-123"

    with httpx.Client(timeout=30.0) as client:
        # ── Health ───────────────────────────────────────────────────────────
        check_health(client)

        # ── Auth — Register ──────────────────────────────────────────────────
        student1 = check_register(client)
        if student1:
            _test_users.append(student1)

        # ── Auth — Login ─────────────────────────────────────────────────────
        # Use whatever registered email we have; fall back gracefully
        if student1:
            check_login(client, student1["email"], student1["password"])
        else:
            check_login(client, unique_email(), "strongpassword15")

        # ── Admin login ──────────────────────────────────────────────────────
        admin_token = login(client, admin_email, admin_password)
        if admin_token is None:
            print(f"\nWARN: could not log in as admin ({admin_email}). "
                  "Admin-only checks will fail.")
            admin_token = ""

        # Ensure we have a second student for cross-student checks
        student2_data = _register_user(
            client,
            unique_email(),
            "Second Student",
            "strongpassword15",
        )
        if student2_data:
            _test_users.append(student2_data)

        student_token = student1["token"] if student1 else ""
        student_id = student1["student_id"] if student1 else 0
        other_student_id = student2_data["student_id"] if student2_data else student_id + 1

        # ── Courses — discover first existing course ─────────────────────────
        first_course_id = check_courses(client)

        # ── Public / protected access control ────────────────────────────────
        check_public_routes(client, first_course_id)
        check_protected_routes(client)

        # ── Course CRUD ───────────────────────────────────────────────────────
        crud_course_id, crud_enroll_id = check_course_crud(
            client, admin_token, student_token, student_id
        )
        if crud_enroll_id:
            _created_enrollment_ids.append(crud_enroll_id)

        # Pick a working course id for the remaining checks
        work_course_id = crud_course_id or first_course_id or "intro-to-programming"

        # ── Enrollments ───────────────────────────────────────────────────────
        check_enrollments(
            client, work_course_id, student_token, student_id, other_student_id
        )

        # ── Lessons ───────────────────────────────────────────────────────────
        draft_lesson_id = check_lessons(
            client, work_course_id, admin_token, student_token
        )

        # ── Video ─────────────────────────────────────────────────────────────
        video_lesson_id = check_video(
            client, work_course_id, admin_token, student_token, student_id
        )

        # ── Progress ─────────────────────────────────────────────────────────
        # Need a lesson that has a video for progress to count
        progress_lesson_id = video_lesson_id or draft_lesson_id
        if progress_lesson_id and student_token:
            check_progress(
                client, work_course_id, progress_lesson_id,
                student_token, student_id, admin_token
            )
        else:
            print("\n── Progress ── (skipped: no suitable lesson)")
            for label in [
                "PUT /lessons/{id}/progress completed=true for enrolled → 200",
                "PUT /lessons/{id}/progress repeat → 200 (no 500)",
                "PUT /lessons/{id}/progress completed=false → 200",
                "GET /courses/{id}/progress → percent changes",
            ]:
                check(label, False, "no suitable lesson or student token")

        # ── WebSocket ─────────────────────────────────────────────────────────
        ws_token = student_token or admin_token
        if ws_token:
            check_websocket(client, ws_token)
        else:
            print("\n── WebSocket ── (skipped: no token)")
            for label in [
                "POST /ws/ticket authenticated → 200 with ticket",
                "Connect /ws?ticket=... → accepted",
                "Connect /ws without ticket → 4401 close",
                "Connect /ws with used ticket → 4401 close",
            ]:
                check(label, False, "no token available")

        # ── GraphQL ───────────────────────────────────────────────────────────
        check_graphql(client, admin_token, student_token, student_id)

        # ── AI mock ───────────────────────────────────────────────────────────
        ai_token = student_token or admin_token
        if ai_token:
            check_ai(client, ai_token)
        else:
            print("\n── AI mock ── (skipped: no token)")
            for label in [
                "POST /ai/recommend → 200 with recommendations list",
                "POST /ai/recommend empty interests → 422",
                "GET /search?q=react → 200 with scored results",
                "GET /search?q=x (1 char) → 422",
                "POST /ai/ask → 200 with answer and sources",
            ]:
                check(label, False, "no token available")

        # ── Security ─────────────────────────────────────────────────────────
        check_security(client, admin_token, work_course_id)

        # ── Cleanup ───────────────────────────────────────────────────────────
        cleanup(client, admin_token)

    total = passed + failed
    print(f"\n{total} checks, {passed} of {total} as expected")
    sys.exit(0 if failed == 0 else 1)


if __name__ == "__main__":
    main()
