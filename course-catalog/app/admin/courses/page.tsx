import { redirect } from "next/navigation";
import { verifySession } from "@/lib/dal";
import { getCourses } from "@/lib/courses";
import AdminCoursesClient from "./AdminCoursesClient";

export default async function AdminCoursesPage() {
  const user = await verifySession();

  if (user.role !== "admin") {
    return (
      <div className="max-w-2xl mx-auto py-10 text-center">
        <h1 className="text-2xl font-bold text-gray-900 mb-2">Недостаточно прав</h1>
        <p className="text-gray-600">Эта страница доступна только администраторам.</p>
      </div>
    );
  }

  const { courses } = await getCourses({ pageSize: 100 });

  return (
    <div className="max-w-5xl mx-auto py-6">
      <h1 className="text-3xl font-bold mb-8">Управление курсами</h1>
      <AdminCoursesClient courses={courses} />
    </div>
  );
}
