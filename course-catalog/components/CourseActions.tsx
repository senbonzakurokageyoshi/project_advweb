"use client";

import { useState, useEffect, useCallback } from "react";
import { useRouter } from "next/navigation";

type Props = {
  courseId: string;
  initialLikes: number;
  initialEnrolled: number;
  initialUserLiked?: boolean;
  isLoggedIn: boolean;
  studentId: number | null;
  userRole: string | null;
};

export default function CourseActions({
  courseId,
  initialLikes,
  initialEnrolled,
  initialUserLiked = false,
  isLoggedIn,
  studentId,
  userRole,
}: Props) {
  const router = useRouter();
  const [likes, setLikes] = useState(initialLikes);
  const [enrolled, setEnrolled] = useState(initialEnrolled);
  const [userLiked, setUserLiked] = useState(initialUserLiked);
  const [enrolling, setEnrolling] = useState(false);
  const [enrollError, setEnrollError] = useState("");
  const [likeError, setLikeError] = useState("");

  // WebSocket for live counter updates
  useEffect(() => {
    if (!isLoggedIn) return;

    let ws: WebSocket | null = null;
    let retryDelay = 1000;
    let retryTimeout: ReturnType<typeof setTimeout>;
    let destroyed = false;

    async function connect() {
      try {
        const ticketRes = await fetch("/api/ws-ticket", { method: "POST" });
        if (!ticketRes.ok) return;
        const { ticket } = await ticketRes.json();
        const wsUrl = process.env.NEXT_PUBLIC_WS_URL ?? "ws://localhost:8000/ws";
        ws = new WebSocket(`${wsUrl}?ticket=${ticket}`);

        ws.onopen = () => {
          retryDelay = 1000;
        };

        ws.onmessage = (e) => {
          try {
            const msg = JSON.parse(e.data);
            if (msg.courseId !== courseId) return;
            if (msg.type === "course.liked" && msg.likes !== undefined) setLikes(msg.likes);
            if (msg.type === "enrollment.created" && msg.enrolled !== undefined) setEnrolled(msg.enrolled);
            if (msg.type === "enrollment.deleted" && msg.enrolled !== undefined) setEnrolled(msg.enrolled);
          } catch {}
        };

        ws.onclose = () => {
          if (destroyed) return;
          fetch(`/api/courses/${courseId}`)
            .then((r) => r.json())
            .then((d) => {
              if (d.likes !== undefined) setLikes(d.likes);
              if (d.enrolledCount !== undefined) setEnrolled(d.enrolledCount);
            })
            .catch(() => {});
          retryTimeout = setTimeout(() => {
            retryDelay = Math.min(retryDelay * 2, 30000);
            if (!destroyed) connect();
          }, retryDelay);
        };
      } catch {}
    }

    connect();
    return () => {
      destroyed = true;
      clearTimeout(retryTimeout);
      ws?.close();
    };
  }, [courseId, isLoggedIn]);

  async function handleLike() {
    if (!isLoggedIn) {
      router.push(`/login?next=/courses/${courseId}`);
      return;
    }
    if (userLiked) return; // already liked
    setLikeError("");
    const res = await fetch(`/api/courses/${courseId}`, { method: "POST" });
    if (res.ok) {
      const data = await res.json();
      setLikes(data.likes);
      setUserLiked(true);
    } else {
      const data = await res.json().catch(() => ({}));
      if (data.title === "already-liked" || res.status === 409) {
        setUserLiked(true);
      } else {
        setLikeError("Не удалось поставить лайк");
      }
    }
  }

  async function handleEnroll() {
    if (!isLoggedIn) {
      router.push(`/login?next=/courses/${courseId}`);
      return;
    }
    if (!studentId) return;
    setEnrolling(true);
    setEnrollError("");
    const res = await fetch("/api/enroll", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ courseId, studentId }),
    });
    setEnrolling(false);
    if (res.ok) {
      // Refetch actual count from server instead of guessing
      const updated = await fetch(`/api/courses/${courseId}`).then(r => r.json()).catch(() => null);
      if (updated?.enrolledCount !== undefined) setEnrolled(updated.enrolledCount);
    } else {
      const body = await res.json().catch(() => ({}));
      setEnrollError(body.detail ?? "Ошибка при записи на курс");
    }
  }

  return (
    <div className="flex flex-col gap-4">
      <div className="flex items-center gap-4">
        {/* Like */}
        <button
          onClick={handleLike}
          disabled={userLiked}
          className={`inline-flex items-center gap-2 px-4 py-2 font-semibold rounded-lg border transition-colors ${
            userLiked
              ? "bg-red-100 text-red-500 border-red-200 cursor-default"
              : "bg-red-50 hover:bg-red-100 text-red-600 border-red-200 cursor-pointer"
          }`}
          aria-label={userLiked ? "Вы уже лайкнули" : "Поставить лайк"}
          title={userLiked ? "Вы уже лайкнули этот курс" : undefined}
        >
          ❤{" "}
          <span aria-live="polite" aria-atomic="true">
            {likes}
          </span>
        </button>

        {/* Enrolled count */}
        <span className="text-sm text-gray-500">
          Записались:{" "}
          <span aria-live="polite" aria-atomic="true">
            {enrolled}
          </span>
        </span>


      </div>

      {likeError && (
        <p role="alert" className="text-sm text-red-600">
          {likeError}
        </p>
      )}

      {/* Enroll */}
      {isLoggedIn && userRole === "student" && studentId && (
        <div>
          <button
            onClick={handleEnroll}
            disabled={enrolling}
            className="px-5 py-2 bg-blue-600 hover:bg-blue-700 text-white font-semibold rounded-lg disabled:opacity-50 transition-colors"
          >
            {enrolling ? "Запись…" : "Записаться"}
          </button>
          {enrollError && (
            <p role="alert" className="mt-2 text-sm text-red-600">
              {enrollError}
            </p>
          )}
        </div>
      )}
    </div>
  );
}
