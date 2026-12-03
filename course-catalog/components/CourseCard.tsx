import Link from "next/link";

const LEVEL_BADGE: Record<string, string> = {
  beginner:     "bg-green-100 text-green-700",
  intermediate: "bg-yellow-100 text-yellow-700",
  advanced:     "bg-red-100 text-red-700",
};

function formatDuration(seconds: number): string {
  const h = Math.floor(seconds / 3600);
  const m = Math.floor((seconds % 3600) / 60);
  if (h > 0) return `${h} ч ${m} мин`;
  return `${m} мин`;
}

type Props = {
  id: string;
  title: string;
  description: string;
  credits: number;
  likes: number;
  level?: string;
  lessonCount?: number;
  durationSeconds?: number;
};

export default function CourseCard({
  id, title, description, credits, likes, level,
  lessonCount = 0, durationSeconds = 0,
}: Props) {
  return (
    <Link
      href={`/courses/${id}`}
      className="group flex flex-col bg-white rounded-xl border border-gray-200 shadow-sm hover:shadow-md transition-shadow p-5 gap-3"
    >
      <div className="flex items-start justify-between gap-2">
        <h2 className="font-semibold text-gray-900 group-hover:text-blue-600 transition-colors leading-snug">
          {title}
        </h2>
        {level && (
          <span
            className={`shrink-0 text-xs px-2 py-0.5 rounded-full font-medium ${LEVEL_BADGE[level] ?? "bg-gray-100 text-gray-600"}`}
          >
            {level}
          </span>
        )}
      </div>

      <p className="text-sm text-gray-500 line-clamp-2">{description}</p>

      <div className="mt-auto flex flex-wrap gap-2 text-xs text-gray-500">
        <span>{credits} кр.</span>
        {lessonCount > 0 && <span>· {lessonCount} уроков</span>}
        {durationSeconds > 0 && <span>· {formatDuration(durationSeconds)}</span>}
        <span className="ml-auto">❤ {likes}</span>
      </div>
    </Link>
  );
}
