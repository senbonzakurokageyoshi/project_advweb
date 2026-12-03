import { getCourses } from "@/lib/courses";
import CourseCard from "@/components/CourseCard";
import CourseFilters from "@/components/CourseFilters";

export default async function CoursesPage({
  searchParams,
}: {
  searchParams: Promise<Record<string, string>>;
}) {
  const sp = await searchParams;
  const level = sp.level ?? "";
  const sort = sp.sort ?? "popular";
  const page = Number(sp.page ?? "1");

  let courses, total;
  try {
    ({ courses, total } = await getCourses({
      level: level || undefined,
      sort,
      page,
      pageSize: 12,
    }));
  } catch {
    return (
      <section>
        <h1 className="text-3xl font-bold text-gray-900 mb-6">Все курсы</h1>
        <p className="text-red-600">Не удалось загрузить курсы. Проверьте соединение с API.</p>
      </section>
    );
  }

  const totalPages = Math.ceil(total / 12);

  return (
    <section>
      <h1 className="text-3xl font-bold text-gray-900 mb-6">Все курсы</h1>

      {/* Filters — client component */}
      <CourseFilters currentLevel={level} currentSort={sort} />

      {courses.length === 0 ? (
        <div className="mt-10 text-center text-gray-500">
          <p>Курсов не найдено. Попробуйте изменить фильтры.</p>
        </div>
      ) : (
        <div className="mt-6 grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-6">
          {courses.map((course) => (
            <CourseCard
              key={course.id}
              id={course.id}
              title={course.title}
              description={course.description}
              credits={course.credits}
              likes={course.likes}
              level={course.level}
              lessonCount={course.lessonCount}
              durationSeconds={course.durationSeconds}
            />
          ))}
        </div>
      )}

      {/* Pagination */}
      {totalPages > 1 && (
        <div className="mt-8 flex justify-center gap-2">
          {Array.from({ length: totalPages }, (_, i) => i + 1).map((p) => (
            <a
              key={p}
              href={`/courses?page=${p}&sort=${sort}&level=${level}`}
              className={`px-3 py-1 rounded border text-sm ${
                p === page
                  ? "bg-blue-600 text-white border-blue-600"
                  : "border-gray-300 text-gray-700 hover:bg-gray-50"
              }`}
            >
              {p}
            </a>
          ))}
        </div>
      )}
    </section>
  );
}
