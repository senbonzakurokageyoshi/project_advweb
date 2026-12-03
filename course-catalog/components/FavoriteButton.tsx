"use client";
import { useState } from "react";

export default function FavoriteButton({
  courseId,
  initialFavorited = false,
}: {
  courseId: string;
  initialFavorited?: boolean;
}) {
  const [favorited, setFavorited] = useState(initialFavorited);
  const [loading, setLoading] = useState(false);

  async function toggle() {
    setLoading(true);
    if (favorited) {
      const res = await fetch(`/api/favorites/${courseId}`, {
        method: "DELETE",
      });
      if (res.ok || res.status === 204) setFavorited(false);
    } else {
      const res = await fetch("/api/favorites", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ courseId }),
      });
      if (res.ok) setFavorited(true);
    }
    setLoading(false);
  }

  return (
    <button
      onClick={toggle}
      disabled={loading}
      title={favorited ? "Убрать из избранного" : "Добавить в избранное"}
      className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-sm font-medium border transition-colors ${
        favorited
          ? "bg-yellow-100 text-yellow-700 border-yellow-200 hover:bg-yellow-200"
          : "bg-gray-50 text-gray-600 border-gray-200 hover:bg-gray-100"
      } disabled:opacity-50`}
    >
      {favorited ? "★ В избранном" : "☆ В избранное"}
    </button>
  );
}
