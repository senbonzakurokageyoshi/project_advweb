"use client";

import { useRouter, useSearchParams } from "next/navigation";
import { useTransition } from "react";

const LEVELS = ["", "beginner", "intermediate", "advanced"] as const;
const LEVEL_LABELS: Record<string, string> = {
  "": "Все уровни",
  beginner: "Начинающий",
  intermediate: "Средний",
  advanced: "Продвинутый",
};

export default function CourseFilters({
  currentLevel,
  currentSort,
}: {
  currentLevel: string;
  currentSort: string;
}) {
  const router = useRouter();
  const params = useSearchParams();
  const [isPending, startTransition] = useTransition();

  function update(key: string, value: string) {
    const sp = new URLSearchParams(params.toString());
    if (value) sp.set(key, value);
    else sp.delete(key);
    sp.delete("page");
    startTransition(() => {
      router.push(`/courses?${sp.toString()}`);
    });
  }

  return (
    <div className="flex flex-wrap gap-3 items-center">
      <select
        value={currentLevel}
        onChange={(e) => update("level", e.target.value)}
        disabled={isPending}
        className="rounded border border-gray-300 px-3 py-1.5 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
        aria-label="Фильтр по уровню"
      >
        {LEVELS.map((l) => (
          <option key={l} value={l}>
            {LEVEL_LABELS[l]}
          </option>
        ))}
      </select>

      <select
        value={currentSort}
        onChange={(e) => update("sort", e.target.value)}
        disabled={isPending}
        className="rounded border border-gray-300 px-3 py-1.5 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
        aria-label="Сортировка"
      >
        <option value="popular">По популярности</option>
        <option value="title">По названию</option>
      </select>

      {isPending && <span className="text-sm text-gray-400">Загрузка…</span>}
    </div>
  );
}
