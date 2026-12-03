import { getJson } from "@/lib/api";

type Student  = { id: number; name: string; email: string };
type Enrollment = { id: number; courseId: string; enrolledAt: string };
type Course   = { id: string; title: string; credits: number; level: string; isElective: boolean };

const levelColor: Record<string, string> = {
  beginner:     "bg-green-100 text-green-700",
  intermediate: "bg-yellow-100 text-yellow-700",
  advanced:     "bg-red-100 text-red-700",
};

export default async function MyCoursesRestPage() {
  // Раунд 1 — параллельно: студент + его записи
  const [student, enrollments] = await Promise.all([
    getJson<Student>("/students/2"),
    getJson<Enrollment[]>("/students/2/enrollments"),
  ]);

  // Раунд 2 — параллельно: каждый курс по отдельности
  const courses = await Promise.all(
    enrollments.map((e) => getJson<Course>(`/courses/${e.courseId}`)),
  );

  return (
    <div className="max-w-2xl mx-auto space-y-6">

      {/* header */}
      <div className="bg-orange-50 border border-orange-200 rounded-xl p-5">
        <div className="flex items-center gap-3 mb-1">
          <span className="text-xs font-semibold uppercase tracking-widest text-orange-500">
            REST
          </span>
          <span className="text-xs text-orange-400">
            — {1 + 1 + courses.length} запроса, 2 раунда
          </span>
        </div>
        <h1 className="text-2xl font-bold text-gray-900">{student.name}</h1>
        <p className="text-sm text-gray-500 mt-0.5">{student.email}</p>
        <p className="text-sm text-gray-600 mt-2">
          Записан на{" "}
          <span className="font-semibold">{courses.length}</span>{" "}
          {courses.length === 1 ? "курс" : "курса"}
        </p>
      </div>

      {/* courses */}
      <ul className="space-y-3">
        {courses.map((c, i) => (
          <li
            key={c.id}
            className="bg-white border border-gray-200 rounded-xl p-4 flex items-start justify-between gap-4 shadow-sm"
          >
            <div className="space-y-1">
              <p className="font-semibold text-gray-900">{c.title}</p>
              <div className="flex flex-wrap gap-2 text-xs">
                <span
                  className={`px-2 py-0.5 rounded-full font-medium ${levelColor[c.level] ?? "bg-gray-100 text-gray-600"}`}
                >
                  {c.level}
                </span>
                {c.isElective && (
                  <span className="px-2 py-0.5 rounded-full bg-purple-100 text-purple-700 font-medium">
                    elective
                  </span>
                )}
                <span className="px-2 py-0.5 rounded-full bg-gray-100 text-gray-600">
                  {c.credits} credits
                </span>
              </div>
              <p className="text-xs text-gray-400">
                Записан:{" "}
                {new Date(enrollments[i].enrolledAt).toLocaleDateString("ru-RU", {
                  day: "numeric", month: "long", year: "numeric",
                })}
              </p>
            </div>
          </li>
        ))}
      </ul>
    </div>
  );
}
