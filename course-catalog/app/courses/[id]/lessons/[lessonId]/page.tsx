import { notFound, redirect } from "next/navigation";
import Link from "next/link";
import { getCourse, getLesson, getLessons, getProgress } from "@/lib/courses";
import { verifySession } from "@/lib/dal";
import { readToken } from "@/lib/session";
import VideoPlayer from "@/components/VideoPlayer";
import ProgressToggle from "@/components/ProgressToggle";

export default async function LessonPage({
  params,
}: {
  params: Promise<{ id: string; lessonId: string }>;
}) {
  const { id: courseId, lessonId } = await params;

  let user: { id: number; role: string; studentId: number | null };
  try {
    user = await verifySession();
  } catch {
    redirect(`/login?next=/courses/${courseId}/lessons/${lessonId}`);
  }

  const token = await readToken();
  if (!token) redirect("/login");

  const [course, lesson, lessons, progress] = await Promise.all([
    getCourse(courseId),
    getLesson(Number(lessonId), token),
    getLessons(courseId, token),
    user.role !== "admin" ? getProgress(courseId, token) : null,
  ]);

  if (!course) notFound();
  if (!lesson) notFound();

  const isCompleted = progress?.completedLessonIds?.includes(lesson.id) ?? false;

  const published = lessons.filter((l) => l.hasVideo !== false);
  const idx = published.findIndex((l) => l.id === lesson.id);
  const prev = idx > 0 ? published[idx - 1] : null;
  const next = idx < published.length - 1 ? published[idx + 1] : null;

  const videoSrc = `/api/lessons/${lesson.id}/video`;

  return (
    <section className="max-w-3xl mx-auto py-6">
      <Link
        href={`/courses/${courseId}`}
        className="text-sm text-blue-600 hover:underline mb-4 inline-block"
      >
        ← {course.title}
      </Link>

      <h1 className="text-2xl font-bold text-gray-900 mb-2">{lesson.title}</h1>

      {lesson.hasVideo ? (
        <VideoPlayer src={videoSrc} lessonId={lesson.id} />
      ) : (
        <div className="bg-gray-100 rounded-xl p-8 text-center text-gray-500 my-4">
          Видео ещё не загружено
        </div>
      )}

      {lesson.description && (
        <p className="mt-4 text-gray-600 leading-relaxed">{lesson.description}</p>
      )}

      {user.role !== "admin" && (
        <div className="mt-6">
          <ProgressToggle
            lessonId={lesson.id}
            courseId={courseId}
            initialCompleted={isCompleted}
          />
        </div>
      )}

      <div className="mt-10 flex justify-between gap-4 border-t pt-4">
        {prev ? (
          <Link
            href={`/courses/${courseId}/lessons/${prev.id}`}
            className="flex items-center gap-1 text-sm text-blue-600 hover:underline"
          >
            ← {prev.title}
          </Link>
        ) : (
          <span />
        )}
        {next && (
          <Link
            href={`/courses/${courseId}/lessons/${next.id}`}
            className="flex items-center gap-1 text-sm text-blue-600 hover:underline"
          >
            {next.title} →
          </Link>
        )}
      </div>
    </section>
  );
}
