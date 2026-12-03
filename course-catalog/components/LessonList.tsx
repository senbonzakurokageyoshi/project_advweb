import Link from "next/link";
import type { Lesson } from "@/lib/courses";

function formatDuration(s: number) {
  const m = Math.floor(s / 60);
  const sec = s % 60;
  return `${m}:${String(sec).padStart(2, "0")}`;
}

export default function LessonList({
  courseId,
  lessons,
  isLoggedIn,
  completedIds = [],
}: {
  courseId: string;
  lessons: Lesson[];
  isLoggedIn: boolean;
  completedIds?: number[];
}) {
  return (
    <ul className="divide-y divide-gray-100 border border-gray-200 rounded-xl overflow-hidden">
      {lessons.map((lesson) => {
        const done = completedIds.includes(lesson.id);

        return (
          <li key={lesson.id} className="flex items-center gap-3 px-4 py-3 bg-white hover:bg-gray-50">
            {/* Position number */}
            <span className="text-sm text-gray-400 w-6 text-right shrink-0">
              {lesson.position}
            </span>

            {/* Title */}
            <div className="flex-1 min-w-0">
              {isLoggedIn ? (
                <Link
                  href={`/courses/${courseId}/lessons/${lesson.id}`}
                  className="font-medium text-gray-900 hover:text-blue-600 truncate block"
                >
                  {lesson.title}
                </Link>
              ) : (
                <span className="font-medium text-gray-900 truncate block">
                  {lesson.title}
                </span>
              )}
            </div>

            {/* Right side: tags + duration + done */}
            <div className="flex items-center gap-2 text-xs text-gray-400 shrink-0">
              {lesson.isPreview && (
                <span className="bg-green-100 text-green-700 px-2 py-0.5 rounded-full font-medium">
                  Превью
                </span>
              )}
              <span>{formatDuration(lesson.durationSeconds)}</span>
              {done && (
                <span className="text-green-500 font-bold text-sm">✓</span>
              )}
              {!isLoggedIn && !lesson.isPreview && (
                <span className="text-gray-300">🔒</span>
              )}
            </div>
          </li>
        );
      })}
    </ul>
  );
}
