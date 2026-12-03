"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";

export default function UnenrollButton({ enrollmentId }: { enrollmentId: number }) {
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const router = useRouter();

  async function handleUnenroll() {
    if (!confirm("Отменить запись на курс?")) return;
    setLoading(true);
    setError("");
    const res = await fetch(`/api/enrollments/${enrollmentId}`, {
      method: "DELETE",
    });
    setLoading(false);
    if (res.ok || res.status === 204) {
      router.refresh();
    } else {
      setError("Не удалось отменить запись");
    }
  }

  return (
    <div className="shrink-0">
      <button
        onClick={handleUnenroll}
        disabled={loading}
        className="text-sm text-red-600 hover:text-red-800 disabled:opacity-50 border border-red-200 rounded px-3 py-1 hover:bg-red-50 transition-colors"
      >
        {loading ? "…" : "Отменить"}
      </button>
      {error && <p role="alert" className="text-xs text-red-600 mt-1">{error}</p>}
    </div>
  );
}
