"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import Link from "next/link";
import type { Course } from "@/lib/courses";

const LEVELS = ["beginner", "intermediate", "advanced"] as const;
const LEVEL_LABEL: Record<string, string> = {
  beginner: "Начинающий", intermediate: "Средний", advanced: "Продвинутый",
};

type FormState = {
  id: string; title: string; description: string;
  credits: string; isElective: boolean; level: string;
};

const EMPTY: FormState = {
  id: "", title: "", description: "", credits: "3", isElective: false, level: "beginner",
};

export default function AdminCoursesClient({ courses: initial }: { courses: Course[] }) {
  const router = useRouter();
  const [courses, setCourses] = useState(initial);
  const [form, setForm] = useState<FormState>(EMPTY);
  const [editing, setEditing] = useState<string | null>(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  function startEdit(c: Course) {
    setEditing(c.id);
    setForm({
      id: c.id, title: c.title, description: c.description,
      credits: String(c.credits), isElective: c.isElective, level: c.level,
    });
    setError("");
  }

  function cancelEdit() {
    setEditing(null);
    setForm(EMPTY);
    setError("");
  }

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setError("");
    setLoading(true);
    const payload = {
      id: form.id, title: form.title, description: form.description,
      credits: Number(form.credits), isElective: form.isElective, level: form.level,
    };

    const url = editing ? `/api/admin/courses/${editing}` : "/api/admin/courses";
    const method = editing ? "PUT" : "POST";

    const res = await fetch(url, {
      method,
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(editing ? { title: payload.title, description: payload.description,
        credits: payload.credits, isElective: payload.isElective, level: payload.level }
        : payload),
    });
    setLoading(false);

    if (res.ok) {
      setForm(EMPTY);
      setEditing(null);
      router.refresh();
    } else {
      const d = await res.json().catch(() => ({}));
      setError(d.detail ?? JSON.stringify(d.errors ?? "Ошибка"));
    }
  }

  async function handleDelete(id: string) {
    if (!confirm(`Удалить курс «${id}»?`)) return;
    const res = await fetch(`/api/admin/courses/${id}`, { method: "DELETE" });
    if (res.ok || res.status === 204) {
      router.refresh();
    } else {
      const d = await res.json().catch(() => ({}));
      alert(d.detail ?? "Не удалось удалить");
    }
  }

  const isEditing = editing !== null;

  return (
    <div className="space-y-8">
      {/* Form */}
      <div className="bg-white border border-gray-200 rounded-xl p-6">
        <h2 className="text-lg font-semibold mb-4">
          {isEditing ? `Редактировать: ${editing}` : "Создать курс"}
        </h2>
        <form onSubmit={handleSubmit} className="grid grid-cols-1 sm:grid-cols-2 gap-4">
          {!isEditing && (
            <div className="flex flex-col gap-1">
              <label className="text-sm font-medium">ID (slug)</label>
              <input
                value={form.id}
                onChange={(e) => setForm((f) => ({ ...f, id: e.target.value }))}
                pattern="^[a-z0-9]+(-[a-z0-9]+)*$"
                maxLength={64}
                required
                placeholder="my-course-id"
                className="rounded border border-gray-300 px-3 py-2 text-sm"
              />
            </div>
          )}

          <div className="flex flex-col gap-1">
            <label className="text-sm font-medium">Название</label>
            <input
              value={form.title}
              onChange={(e) => setForm((f) => ({ ...f, title: e.target.value }))}
              minLength={3} maxLength={120} required
              className="rounded border border-gray-300 px-3 py-2 text-sm"
            />
          </div>

          <div className="flex flex-col gap-1 sm:col-span-2">
            <label className="text-sm font-medium">Описание</label>
            <textarea
              value={form.description}
              onChange={(e) => setForm((f) => ({ ...f, description: e.target.value }))}
              maxLength={2000} rows={3}
              className="rounded border border-gray-300 px-3 py-2 text-sm resize-none"
            />
          </div>

          <div className="flex flex-col gap-1">
            <label className="text-sm font-medium">Кредиты</label>
            <input
              type="number" min={1} required
              value={form.credits}
              onChange={(e) => setForm((f) => ({ ...f, credits: e.target.value }))}
              className="rounded border border-gray-300 px-3 py-2 text-sm"
            />
          </div>

          <div className="flex flex-col gap-1">
            <label className="text-sm font-medium">Уровень</label>
            <select
              value={form.level}
              onChange={(e) => setForm((f) => ({ ...f, level: e.target.value }))}
              className="rounded border border-gray-300 px-3 py-2 text-sm"
            >
              {LEVELS.map((l) => <option key={l} value={l}>{LEVEL_LABEL[l]}</option>)}
            </select>
          </div>

          <div className="flex items-center gap-2">
            <input
              type="checkbox" id="isElective"
              checked={form.isElective}
              onChange={(e) => setForm((f) => ({ ...f, isElective: e.target.checked }))}
            />
            <label htmlFor="isElective" className="text-sm">Элективный</label>
          </div>

          {error && (
            <p role="alert" className="sm:col-span-2 text-sm text-red-600 bg-red-50 p-2 rounded">
              {error}
            </p>
          )}

          <div className="flex gap-2 sm:col-span-2">
            <button
              type="submit" disabled={loading}
              className="px-4 py-2 bg-blue-600 text-white text-sm rounded hover:bg-blue-700 disabled:opacity-50"
            >
              {loading ? "…" : isEditing ? "Сохранить" : "Создать"}
            </button>
            {isEditing && (
              <button type="button" onClick={cancelEdit}
                className="px-4 py-2 border border-gray-300 text-sm rounded hover:bg-gray-50">
                Отмена
              </button>
            )}
          </div>
        </form>
      </div>

      {/* Table */}
      <div className="overflow-x-auto rounded-xl border border-gray-200">
        <table className="w-full text-sm">
          <thead className="bg-gray-50 border-b border-gray-200">
            <tr>
              <th className="px-4 py-3 text-left font-medium text-gray-600">ID</th>
              <th className="px-4 py-3 text-left font-medium text-gray-600">Название</th>
              <th className="px-4 py-3 text-left font-medium text-gray-600">Уровень</th>
              <th className="px-4 py-3 text-left font-medium text-gray-600">Кр.</th>
              <th className="px-4 py-3 text-left font-medium text-gray-600">❤</th>
              <th className="px-4 py-3" />
            </tr>
          </thead>
          <tbody className="divide-y divide-gray-100">
            {courses.map((c) => (
              <tr key={c.id} className="bg-white hover:bg-gray-50">
                <td className="px-4 py-3 font-mono text-xs text-gray-500">{c.id}</td>
                <td className="px-4 py-3">{c.title}</td>
                <td className="px-4 py-3">{LEVEL_LABEL[c.level] ?? c.level}</td>
                <td className="px-4 py-3">{c.credits}</td>
                <td className="px-4 py-3">{c.likes}</td>
                <td className="px-4 py-3 flex gap-2 justify-end">
                  <Link
                    href={`/admin/courses/${c.id}/lessons`}
                    className="text-indigo-600 hover:underline text-xs"
                  >
                    Уроки
                  </Link>
                  <button onClick={() => startEdit(c)}
                    className="text-blue-600 hover:underline text-xs">
                    Изменить
                  </button>
                  <button onClick={() => handleDelete(c.id)}
                    className="text-red-600 hover:underline text-xs">
                    Удалить
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
