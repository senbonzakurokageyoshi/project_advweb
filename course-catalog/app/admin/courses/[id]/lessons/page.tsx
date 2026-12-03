import { verifySession } from "@/lib/dal";
import { readToken } from "@/lib/session";
import { redirect } from "next/navigation";
import Link from "next/link";
import AdminLessonsClient from "./AdminLessonsClient";

const API_URL = process.env.API_URL ?? "http://localhost:8000";

export default async function AdminLessonsPage({
  params,
}: {
  params: Promise<{ id: string }>;
}) {
  const { id } = await params;
  const user = await verifySession();
  if (user.role !== "admin") redirect("/admin/courses");

  const token = await readToken();

  // Fetch course
  const courseRes = await fetch(`${API_URL}/courses/${id}`, {
    headers: { Authorization: `Bearer ${token}` },
    cache: "no-store",
  });
  if (!courseRes.ok) redirect("/admin/courses");
  const course = await courseRes.json();

  // Fetch lessons (admin sees all including drafts)
  const lessonsRes = await fetch(`${API_URL}/courses/${id}/lessons`, {
    headers: { Authorization: `Bearer ${token}` },
    cache: "no-store",
  });
  const lessons = lessonsRes.ok ? await lessonsRes.json() : [];

  return (
    <div className="max-w-5xl mx-auto py-6">
      <Link
        href="/admin/courses"
        className="text-sm text-blue-600 hover:underline mb-4 inline-block"
      >
        ← Курсы
      </Link>
      <h1 className="text-2xl font-bold mb-2">Уроки: {course.title}</h1>
      <AdminLessonsClient courseId={id} initialLessons={lessons} maxVideoMb={50} />
    </div>
  );
}
