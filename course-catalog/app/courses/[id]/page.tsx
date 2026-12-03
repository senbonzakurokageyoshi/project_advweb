import { notFound } from "next/navigation";
import Link from "next/link";
import { getCourse, getLessons, getProgress } from "@/lib/courses";
import { verifySession } from "@/lib/dal";
import { readToken } from "@/lib/session";
import CourseActions from "@/components/CourseActions";
import LessonList from "@/components/LessonList";
import SimilarCourses from "@/components/SimilarCourses";
import FavoriteButton from "@/components/FavoriteButton";
import { API_URL } from "@/lib/api";

function formatDuration(s: number) {
  const h = Math.floor(s / 3600);
  const m = Math.floor((s % 3600) / 60);
  return h > 0 ? `${h} ч ${m} мин` : `${m} мин`;
}

const LEVEL_LABEL: Record<string, string> = {
  beginner: "Начинающий",
  intermediate: "Средний",
  advanced: "Продвинутый",
};

export default async function CoursePage({
  params,
}: {
  params: Promise<{ id: string }>;
}) {
  const { id } = await params;

  let user: { id: number; role: string; studentId: number | null } | null = null;
  let token: string | undefined;
  try {
    token = await readToken();
    if (token) user = await verifySession();
  } catch {
    user = null;
  }

  const [course, lessons, progress] = await Promise.all([
    getCourse(id, token),
    getLessons(id, token),
    user && token ? getProgress(id, token).catch(() => null) : null,
  ]);

  if (!course) notFound();

  // Check if this course is in the user's favorites
  let isFavorited = false;
  if (user && user.role === "student" && token) {
    try {
      const favRes = await fetch(`${API_URL}/favorites`, {
        headers: { Authorization: `Bearer ${token}` },
        cache: "no-store",
      });
      if (favRes.ok) {
        const favs: Array<{ courseId: string }> = await favRes.json();
        isFavorited = favs.some((f) => f.courseId === id);
      }
    } catch {}
  }

  const completedIds = progress?.completedLessonIds ?? [];

  return (
    <section className="max-w-2xl mx-auto py-6">
      <Link href="/courses" className="text-sm text-blue-600 hover:underline mb-6 inline-block">
        ← Все курсы
      </Link>

      <h1 className="text-3xl font-bold text-gray-900 mb-3">{course.title}</h1>
      <p className="text-gray-600 text-lg mb-6">{course.description}</p>

      <div className="flex flex-wrap items-center gap-3 mb-8">
        <span className="bg-blue-50 text-blue-700 px-3 py-1 rounded-full text-sm font-medium">
          {course.credits} кредитов
        </span>
        <span className="bg-gray-100 text-gray-700 px-3 py-1 rounded-full text-sm">
          {LEVEL_LABEL[course.level] ?? course.level}
        </span>
        {course.isElective && (
          <span className="bg-yellow-50 text-yellow-700 px-3 py-1 rounded-full text-sm font-medium">
            Элективный
          </span>
        )}
        {course.lessonCount > 0 && (
          <span className="text-sm text-gray-500">
            {course.lessonCount} уроков · {formatDuration(course.durationSeconds)}
          </span>
        )}
      </div>

      <CourseActions
        courseId={course.id}
        initialLikes={course.likes}
        initialEnrolled={course.enrolledCount}
        initialUserLiked={course.userLiked ?? false}
        isLoggedIn={user !== null}
        studentId={user?.studentId ?? null}
        userRole={user?.role ?? null}
      />

      {user !== null && user.role === "student" && (
        <div className="mt-4">
          <FavoriteButton courseId={id} initialFavorited={isFavorited} />
        </div>
      )}

      {lessons.length > 0 && (
        <div className="mt-10">
          <h2 className="text-xl font-semibold mb-4">Уроки</h2>
          <LessonList
            courseId={id}
            lessons={lessons}
            isLoggedIn={user !== null}
            completedIds={completedIds}
          />
        </div>
      )}

      <SimilarCourses courseId={id} />
    </section>
  );
}
