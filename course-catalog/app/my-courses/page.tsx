import { verifySession } from "@/lib/dal";
import { readToken } from "@/lib/session";
import { gql } from "@/lib/graphql";
import Link from "next/link";
import UnenrollButton from "@/components/UnenrollButton";

const MY_COURSES = `
  query MyCourses($id: ID!) {
    student(id: $id) {
      name
      enrollments {
        id
        enrolledAt
        course {
          id
          title
          credits
          level
          isElective
          lessonsCount
          durationSeconds
        }
        progress {
          completedLessons
          totalLessons
          percent
          nextLessonId
        }
      }
    }
  }
`;

type Enrollment = {
  id: string;
  enrolledAt: string;
  course: {
    id: string;
    title: string;
    credits: number;
    level: string;
    isElective: boolean;
    lessonsCount: number;
    durationSeconds: number;
  };
  progress: {
    completedLessons: number;
    totalLessons: number;
    percent: number;
    nextLessonId: number | null;
  } | null;
};

type MyCoursesData = {
  student: { name: string; enrollments: Enrollment[] } | null;
};

const LEVEL_COLOR: Record<string, string> = {
  beginner:     "bg-green-100 text-green-700",
  intermediate: "bg-yellow-100 text-yellow-700",
  advanced:     "bg-red-100 text-red-700",
};

export default async function MyCoursesPage() {
  const user = await verifySession();
  const token = await readToken();

  if (!user.studentId) {
    return (
      <div className="max-w-2xl mx-auto text-center py-16">
        <p className="text-gray-600">У вашего аккаунта нет профиля студента.</p>
      </div>
    );
  }

  let student: MyCoursesData["student"] = null;
  try {
    const data = await gql<MyCoursesData>(
      MY_COURSES,
      { id: String(user.studentId) },
      token ?? undefined,
    );
    student = data.student;
  } catch {
    return (
      <div className="max-w-2xl mx-auto">
        <p className="text-red-600">Не удалось загрузить данные. Попробуйте позже.</p>
      </div>
    );
  }

  if (!student) {
    return (
      <div className="max-w-2xl mx-auto">
        <p className="text-gray-600">Студент не найден.</p>
      </div>
    );
  }

  const enrollments = student.enrollments ?? [];

  return (
    <div className="max-w-2xl mx-auto space-y-6">
      <div className="bg-blue-50 border border-blue-200 rounded-xl p-5">
        <h1 className="text-2xl font-bold text-gray-900">
          Мои курсы — {student.name}
        </h1>
        <p className="text-sm text-gray-600 mt-1">
          Записан на{" "}
          <span className="font-semibold">{enrollments.length}</span>{" "}
          {enrollments.length === 1 ? "курс" : "курса"}
        </p>
      </div>

      {enrollments.length === 0 ? (
        <div className="text-center py-12 text-gray-500">
          <p className="mb-4">Вы ещё не записаны ни на один курс.</p>
          <Link href="/courses" className="text-blue-600 hover:underline font-medium">
            Перейти в каталог →
          </Link>
        </div>
      ) : (
        <ul className="space-y-4">
          {enrollments.map(({ id, enrolledAt, course, progress }) => (
            <li
              key={id}
              className="bg-white border border-gray-200 rounded-xl p-5 shadow-sm"
            >
              <div className="flex items-start justify-between gap-4">
                <div className="space-y-1 flex-1 min-w-0">
                  <Link
                    href={`/courses/${course.id}`}
                    className="font-semibold text-gray-900 hover:text-blue-600"
                  >
                    {course.title}
                  </Link>
                  <div className="flex flex-wrap gap-2 text-xs mt-1">
                    <span className={`px-2 py-0.5 rounded-full font-medium ${LEVEL_COLOR[course.level] ?? "bg-gray-100 text-gray-600"}`}>
                      {course.level}
                    </span>
                    <span className="px-2 py-0.5 rounded-full bg-gray-100 text-gray-600">
                      {course.credits} кр.
                    </span>
                    {course.isElective && (
                      <span className="px-2 py-0.5 rounded-full bg-purple-100 text-purple-700">
                        электив
                      </span>
                    )}
                  </div>
                  <p className="text-xs text-gray-400">
                    Записан: {new Date(enrolledAt).toLocaleDateString("ru-RU")}
                  </p>

                  {/* Progress bar */}
                  {progress && progress.totalLessons > 0 && (
                    <div className="mt-3">
                      <div className="flex justify-between text-xs text-gray-500 mb-1">
                        <span>{progress.completedLessons}/{progress.totalLessons} уроков</span>
                        <span>{progress.percent}%</span>
                      </div>
                      <div className="h-2 bg-gray-100 rounded-full overflow-hidden">
                        <div
                          className="h-full bg-blue-500 rounded-full transition-all"
                          style={{ width: `${progress.percent}%` }}
                        />
                      </div>
                      {progress.nextLessonId && (
                        <Link
                          href={`/courses/${course.id}/lessons/${progress.nextLessonId}`}
                          className="mt-2 inline-block text-sm text-blue-600 hover:underline"
                        >
                          Продолжить →
                        </Link>
                      )}
                    </div>
                  )}
                </div>

                <UnenrollButton enrollmentId={Number(id)} />
              </div>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
