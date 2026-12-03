"""REST: translating errors into Problem Details format (RFC 9457)."""

import logging
from http import HTTPStatus

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from services import ServiceError

log = logging.getLogger("api")
BASE = "https://example.com/problems/"

PROBLEMS: dict[str, tuple[int, str, str]] = {
    "EMAIL_TAKEN":            (409, "email-taken",            "Email already in use"),
    "ALREADY_ENROLLED":       (409, "already-enrolled",       "Already enrolled"),
    "COURSE_NOT_FOUND":       (404, "course-not-found",       "Course not found"),
    "STUDENT_NOT_FOUND":      (404, "student-not-found",      "Student not found"),
    "ENROLLMENT_NOT_FOUND":   (404, "enrollment-not-found",   "Enrollment not found"),
    "LESSON_NOT_FOUND":       (404, "lesson-not-found",       "Lesson not found"),
    "VIDEO_NOT_FOUND":        (404, "video-not-found",        "Video not found"),
    "VIDEO_TOO_LARGE":        (413, "video-too-large",        "Video file too large"),
    "UNSUPPORTED_VIDEO_TYPE": (415, "unsupported-video-type", "Unsupported video type"),
    "COURSE_ID_TAKEN":        (409, "course-id-taken",        "Course ID already in use"),
    "COURSE_HAS_ENROLLMENTS": (409, "course-has-enrollments", "Course has active enrollments"),
    "ALREADY_LIKED":          (409, "already-liked",          "You already liked this course"),
    "AI_UNAVAILABLE":         (503, "ai-unavailable",         "AI service unavailable"),
    "AI_BAD_RESPONSE":        (502, "ai-bad-response",        "AI returned an invalid response"),
    "RATE_LIMITED":           (429, "rate-limited",           "Too many requests"),
    "ALREADY_FAVORITED":      (409, "already-favorited",      "Already in favorites"),
    "FAVORITE_NOT_FOUND":     (404, "favorite-not-found",     "Favorite not found"),
}


def problem(
    request: Request,
    status: int,
    title: str,
    detail: str | None = None,
    type_slug: str = "about:blank",
    headers: dict | None = None,
    **extra,
) -> JSONResponse:
    body: dict = {"type": type_slug, "title": title, "status": status}
    if detail is not None:
        body["detail"] = detail
    body["instance"] = request.url.path
    body.update(extra)
    return JSONResponse(body, status_code=status, headers=headers,
                        media_type="application/problem+json")


def install(app: FastAPI) -> None:
    @app.exception_handler(ServiceError)
    async def on_service_error(request: Request, exc: ServiceError):
        entry = PROBLEMS.get(exc.code)
        if entry is None:
            log.exception("Unknown ServiceError code: %s", exc.code)
            return problem(request, 500, "Internal Server Error",
                           type_slug=BASE + "internal")
        status, slug, title = entry
        hdrs: dict | None = None
        if exc.retry_after:
            hdrs = {"Retry-After": str(exc.retry_after)}
        if status in (401, 403, 429):
            log.warning("Denied %s %s: %s", request.method, request.url.path, exc.code)
        return problem(request, status, title, detail=exc.message,
                       type_slug=BASE + slug, headers=hdrs)

    @app.exception_handler(StarletteHTTPException)
    async def on_http_error(request: Request, exc: StarletteHTTPException):
        title = HTTPStatus(exc.status_code).phrase
        detail = exc.detail if exc.detail != title else None
        if exc.status_code in (401, 403, 429):
            log.warning("HTTP %d %s %s", exc.status_code, request.method, request.url.path)
        return problem(request, exc.status_code, title, detail=detail,
                       headers=exc.headers)

    @app.exception_handler(RequestValidationError)
    async def on_validation_error(request: Request, exc: RequestValidationError):
        errors = []
        for e in exc.errors():
            field = ".".join(str(loc) for loc in e["loc"] if loc != "body")
            errors.append({"field": field, "message": e["msg"]})
        return problem(request, 422, "Validation Error",
                       detail="Request validation failed",
                       type_slug=BASE + "validation-error",
                       errors=errors)

    @app.exception_handler(Exception)
    async def on_unhandled(request: Request, exc: Exception):
        log.exception("Unhandled error on %s %s", request.method, request.url.path)
        return problem(request, 500, "Internal Server Error",
                       type_slug=BASE + "internal")
