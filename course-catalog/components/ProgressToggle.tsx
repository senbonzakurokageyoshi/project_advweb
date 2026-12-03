"use client";

import { useState } from "react";

export default function ProgressToggle({
  lessonId,
  courseId,
  initialCompleted = false,
}: {
  lessonId: number;
  courseId: string;
  initialCompleted?: boolean;
}) {
  const [completed, setCompleted] = useState(initialCompleted);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  async function toggle() {
    setLoading(true);
    setError("");
    const res = await fetch(`/api/lessons/${lessonId}/progress`, {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ completed: !completed }),
    });
    setLoading(false);
    if (res.ok) {
      setCompleted((c) => !c);
    } else {
      const data = await res.json().catch(() => ({}));
      setError(data.detail ?? "Не удалось обновить прогресс");
    }
  }

  return (
    <div className="flex items-center gap-3">
      <button
        onClick={toggle}
        disabled={loading}
        className={`inline-flex items-center gap-2 px-4 py-2 rounded-lg text-sm font-semibold transition-all ${
          completed
            ? "bg-green-500 text-white hover:bg-green-600 shadow-sm"
            : "bg-gray-100 text-gray-700 hover:bg-gray-200 border border-gray-200"
        } disabled:opacity-50`}
      >
        {loading ? (
          <span className="animate-pulse">…</span>
        ) : completed ? (
          <>✓ Пройдено</>
        ) : (
          <>Отметить пройденным</>
        )}
      </button>
      {error && (
        <p role="alert" className="text-sm text-red-600">
          {error}
        </p>
      )}
    </div>
  );
}
