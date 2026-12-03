"use client";

import { useState, useRef } from "react";
import { useRouter } from "next/navigation";

type Lesson = {
  id: number;
  position: number;
  title: string;
  durationSeconds: number;
  isPreview: boolean;
  description?: string;
  hasVideo?: boolean;
  videoType?: string;
  videoSize?: number;
  courseId?: string;
};

type FormState = {
  title: string;
  description: string;
  durationMinutes: string;
  durationSeconds: string;
  position: string;
  isPreview: boolean;
};

const EMPTY: FormState = {
  title: "",
  description: "",
  durationMinutes: "0",
  durationSeconds: "0",
  position: "",
  isPreview: false,
};

function formatDuration(totalSeconds: number): string {
  const m = Math.floor(totalSeconds / 60);
  const s = totalSeconds % 60;
  return `${String(m).padStart(2, "0")}:${String(s).padStart(2, "0")}`;
}

export default function AdminLessonsClient({
  courseId,
  initialLessons,
  maxVideoMb,
}: {
  courseId: string;
  initialLessons: Lesson[];
  maxVideoMb: number;
}) {
  const router = useRouter();
  const fileInputRef = useRef<HTMLInputElement>(null);

  const [lessons, setLessons] = useState<Lesson[]>(initialLessons);
  const [form, setForm] = useState<FormState>(EMPTY);
  const [editing, setEditing] = useState<number | null>(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  // Video upload state
  const [uploadingFor, setUploadingFor] = useState<number | null>(null);
  const [uploadProgress, setUploadProgress] = useState<string>("");
  const [uploadError, setUploadError] = useState("");

  function startEdit(lesson: Lesson) {
    setEditing(lesson.id);
    setForm({
      title: lesson.title,
      description: lesson.description ?? "",
      durationMinutes: String(Math.floor(lesson.durationSeconds / 60)),
      durationSeconds: String(lesson.durationSeconds % 60),
      position: String(lesson.position),
      isPreview: lesson.isPreview,
    });
    setError("");
    setUploadingFor(null);
    setUploadError("");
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

    const durationSeconds =
      Number(form.durationMinutes) * 60 + Number(form.durationSeconds);

    const payload: Record<string, unknown> = {
      title: form.title,
      description: form.description,
      durationSeconds,
      isPreview: form.isPreview,
    };
    if (form.position !== "") {
      payload.position = Number(form.position);
    }

    let res: Response;
    if (editing !== null) {
      res = await fetch(`/api/admin/lessons/${editing}`, {
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
    } else {
      res = await fetch(`/api/admin/lessons?courseId=${courseId}`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
    }

    setLoading(false);

    if (res.ok) {
      const saved: Lesson = await res.json();
      if (editing !== null) {
        setLessons((prev) =>
          prev.map((l) => (l.id === editing ? saved : l))
        );
        setEditing(null);
        setForm(EMPTY);
        router.refresh();
      } else {
        setLessons((prev) => [...prev, saved]);
        setForm(EMPTY);
        setUploadingFor(saved.id);
      }
    } else {
      const d = await res.json().catch(() => ({}));
      setError(d.detail ?? JSON.stringify(d.errors ?? "Ошибка"));
    }
  }

  async function handleDelete(lesson: Lesson) {
    if (!confirm(`Удалить урок «${lesson.title}»?`)) return;
    const res = await fetch(`/api/admin/lessons/${lesson.id}`, {
      method: "DELETE",
    });
    if (res.ok || res.status === 204) {
      setLessons((prev) => prev.filter((l) => l.id !== lesson.id));
      if (uploadingFor === lesson.id) setUploadingFor(null);
      router.refresh();
    } else {
      const d = await res.json().catch(() => ({}));
      alert(d.detail ?? "Не удалось удалить");
    }
  }

  async function handleVideoUpload(lessonId: number) {
    const file = fileInputRef.current?.files?.[0];
    if (!file) return;

    const maxBytes = maxVideoMb * 1024 * 1024;
    if (file.size > maxBytes) {
      setUploadError(`Файл превышает ${maxVideoMb} МБ`);
      return;
    }

    setUploadError("");
    setUploadProgress("Загрузка…");

    const res = await fetch(`/api/admin/lessons/${lessonId}/video`, {
      method: "PUT",
      headers: { "Content-Type": file.type || "application/octet-stream" },
      body: file,
    });

    if (res.ok) {
      setUploadProgress("Видео загружено ✓");
      setLessons((prev) =>
        prev.map((l) =>
          l.id === lessonId
            ? { ...l, hasVideo: true, videoType: file.type, videoSize: file.size }
            : l
        )
      );
      router.refresh();
    } else {
      const d = await res.json().catch(() => ({}));
      setUploadError(d.detail ?? "Ошибка загрузки видео");
      setUploadProgress("");
    }
  }

  const isEditing = editing !== null;

  return (
    <div className="space-y-8 mt-6">
      {/* Form */}
      <div className="bg-white border border-gray-200 rounded-xl p-6">
        <h2 className="text-lg font-semibold mb-4">
          {isEditing ? "Редактировать урок" : "Добавить урок"}
        </h2>
        <form onSubmit={handleSubmit} className="grid grid-cols-1 sm:grid-cols-2 gap-4">
          {/* Title */}
          <div className="flex flex-col gap-1 sm:col-span-2">
            <label className="text-sm font-medium">Название</label>
            <input
              value={form.title}
              onChange={(e) => setForm((f) => ({ ...f, title: e.target.value }))}
              minLength={3}
              maxLength={120}
              required
              className="rounded border border-gray-300 px-3 py-2 text-sm"
            />
          </div>

          {/* Description */}
          <div className="flex flex-col gap-1 sm:col-span-2">
            <label className="text-sm font-medium">Описание</label>
            <textarea
              value={form.description}
              onChange={(e) => setForm((f) => ({ ...f, description: e.target.value }))}
              maxLength={2000}
              rows={3}
              className="rounded border border-gray-300 px-3 py-2 text-sm resize-none"
            />
          </div>

          {/* Duration */}
          <div className="flex flex-col gap-1">
            <label className="text-sm font-medium">Длительность (мм : сс)</label>
            <div className="flex gap-2 items-center">
              <input
                type="number"
                min={0}
                max={999}
                value={form.durationMinutes}
                onChange={(e) =>
                  setForm((f) => ({ ...f, durationMinutes: e.target.value }))
                }
                className="w-20 rounded border border-gray-300 px-3 py-2 text-sm"
                placeholder="мм"
              />
              <span className="text-gray-500">:</span>
              <input
                type="number"
                min={0}
                max={59}
                value={form.durationSeconds}
                onChange={(e) =>
                  setForm((f) => ({ ...f, durationSeconds: e.target.value }))
                }
                className="w-20 rounded border border-gray-300 px-3 py-2 text-sm"
                placeholder="сс"
              />
            </div>
          </div>

          {/* Position */}
          <div className="flex flex-col gap-1">
            <label className="text-sm font-medium">Позиция (необязательно)</label>
            <input
              type="number"
              min={1}
              value={form.position}
              onChange={(e) => setForm((f) => ({ ...f, position: e.target.value }))}
              placeholder="Авто"
              className="rounded border border-gray-300 px-3 py-2 text-sm"
            />
          </div>

          {/* isPreview */}
          <div className="flex items-center gap-2">
            <input
              type="checkbox"
              id="isPreview"
              checked={form.isPreview}
              onChange={(e) =>
                setForm((f) => ({ ...f, isPreview: e.target.checked }))
              }
            />
            <label htmlFor="isPreview" className="text-sm">
              Доступен без подписки (превью)
            </label>
          </div>

          {error && (
            <p
              role="alert"
              className="sm:col-span-2 text-sm text-red-600 bg-red-50 p-2 rounded"
            >
              {error}
            </p>
          )}

          <div className="flex gap-2 sm:col-span-2">
            <button
              type="submit"
              disabled={loading}
              className="px-4 py-2 bg-blue-600 text-white text-sm rounded hover:bg-blue-700 disabled:opacity-50"
            >
              {loading ? "…" : isEditing ? "Сохранить" : "Создать"}
            </button>
            {isEditing && (
              <button
                type="button"
                onClick={cancelEdit}
                className="px-4 py-2 border border-gray-300 text-sm rounded hover:bg-gray-50"
              >
                Отмена
              </button>
            )}
          </div>
        </form>
      </div>

      {/* Video upload panel — shown after a new lesson is created */}
      {uploadingFor !== null && (
        <div className="bg-blue-50 border border-blue-200 rounded-xl p-6 space-y-3">
          <h2 className="text-lg font-semibold text-blue-900">
            Загрузить видео для урока #{uploadingFor}
          </h2>
          <p className="text-sm text-blue-700">
            Принимаются файлы .mp4 и .webm, не более {maxVideoMb} МБ.
          </p>
          <div className="flex flex-wrap items-center gap-3">
            <input
              ref={fileInputRef}
              type="file"
              accept=".mp4,.webm,video/mp4,video/webm"
              className="text-sm"
              onChange={() => {
                setUploadProgress("");
                setUploadError("");
              }}
            />
            <button
              type="button"
              disabled={!!uploadProgress && !uploadError}
              onClick={() => handleVideoUpload(uploadingFor)}
              className="px-4 py-2 bg-blue-600 text-white text-sm rounded hover:bg-blue-700 disabled:opacity-50"
            >
              {uploadProgress && !uploadError ? "Загрузка…" : "Загрузить"}
            </button>
            <button
              type="button"
              onClick={() => {
                setUploadingFor(null);
                setUploadProgress("");
                setUploadError("");
              }}
              className="text-sm text-gray-500 hover:underline"
            >
              Пропустить
            </button>
          </div>
          {uploadProgress && !uploadError && (
            <p className="text-sm text-blue-700">{uploadProgress}</p>
          )}
          {uploadError && (
            <p role="alert" className="text-sm text-red-600 bg-red-50 p-2 rounded">
              {uploadError}
            </p>
          )}
        </div>
      )}

      {/* Lessons table */}
      <div className="overflow-x-auto rounded-xl border border-gray-200">
        <table className="w-full text-sm">
          <thead className="bg-gray-50 border-b border-gray-200">
            <tr>
              <th className="px-4 py-3 text-left font-medium text-gray-600">#</th>
              <th className="px-4 py-3 text-left font-medium text-gray-600">Название</th>
              <th className="px-4 py-3 text-left font-medium text-gray-600">Длит.</th>
              <th className="px-4 py-3 text-left font-medium text-gray-600">Размер</th>
              <th className="px-4 py-3 text-left font-medium text-gray-600">Статус</th>
              <th className="px-4 py-3" />
            </tr>
          </thead>
          <tbody className="divide-y divide-gray-100">
            {lessons.length === 0 && (
              <tr>
                <td
                  colSpan={6}
                  className="px-4 py-6 text-center text-sm text-gray-400"
                >
                  Уроков пока нет
                </td>
              </tr>
            )}
            {lessons.map((lesson) => (
              <tr key={lesson.id} className="bg-white hover:bg-gray-50">
                <td className="px-4 py-3 text-gray-500">{lesson.position}</td>
                <td className="px-4 py-3 font-medium">{lesson.title}</td>
                <td className="px-4 py-3 font-mono text-xs text-gray-500">
                  {formatDuration(lesson.durationSeconds)}
                </td>
                <td className="px-4 py-3 text-xs text-gray-500">
                  {lesson.videoSize != null
                    ? `${Math.round(lesson.videoSize / 1024)} КБ`
                    : "—"}
                </td>
                <td className="px-4 py-3">
                  <span className="flex flex-wrap gap-1">
                    {lesson.isPreview && (
                      <span className="inline-block px-2 py-0.5 text-xs rounded-full bg-green-100 text-green-700">
                        Превью
                      </span>
                    )}
                    {lesson.hasVideo ? (
                      <span className="inline-block px-2 py-0.5 text-xs rounded-full bg-blue-100 text-blue-700">
                        Видео
                      </span>
                    ) : (
                      <span className="inline-block px-2 py-0.5 text-xs rounded-full bg-gray-100 text-gray-500">
                        Черновик
                      </span>
                    )}
                  </span>
                </td>
                <td className="px-4 py-3">
                  <span className="flex gap-2 justify-end">
                    <button
                      onClick={() => {
                        setUploadingFor(lesson.id);
                        setUploadProgress("");
                        setUploadError("");
                      }}
                      className="text-blue-500 hover:underline text-xs"
                    >
                      Видео
                    </button>
                    <button
                      onClick={() => startEdit(lesson)}
                      className="text-blue-600 hover:underline text-xs"
                    >
                      Изменить
                    </button>
                    <button
                      onClick={() => handleDelete(lesson)}
                      className="text-red-600 hover:underline text-xs"
                    >
                      Удалить
                    </button>
                  </span>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
