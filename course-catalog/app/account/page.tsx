import { verifySession } from "@/lib/dal";
import { readToken } from "@/lib/session";
import { logout } from "./actions";

export default async function AccountPage() {
  const user = await verifySession();
  const token = await readToken();

  // Fetch student name and enrollment count
  let studentName = "";
  let enrollmentCount = 0;

  if (user.studentId && token) {
    try {
      const res = await fetch(
        `${process.env.API_URL}/students/${user.studentId}`,
        { headers: { Authorization: `Bearer ${token}` }, cache: "no-store" },
      );
      if (res.ok) {
        const data = await res.json();
        studentName = data.name ?? "";
      }
    } catch {}

    try {
      const res = await fetch(
        `${process.env.API_URL}/students/${user.studentId}/enrollments`,
        { headers: { Authorization: `Bearer ${token}` }, cache: "no-store" },
      );
      if (res.ok) {
        const data = await res.json();
        enrollmentCount = Array.isArray(data) ? data.length : 0;
      }
    } catch {}
  }

  const displayName = studentName || user.email;
  const initials = displayName.slice(0, 2).toUpperCase();
  const roleLabel = user.role === "admin" ? "Администратор" : "Студент";
  const roleBadge =
    user.role === "admin"
      ? "bg-purple-100 text-purple-700"
      : "bg-blue-100 text-blue-700";

  return (
    <div className="max-w-lg mx-auto py-8 space-y-6">
      <div className="bg-white border border-gray-200 rounded-2xl p-6 shadow-sm space-y-4">
        <div className="flex items-center gap-4">
          <div className="w-14 h-14 rounded-full bg-blue-600 flex items-center justify-center text-white text-xl font-bold select-none">
            {initials}
          </div>
          <div>
            <p className="font-semibold text-gray-900 text-lg">{displayName}</p>
            {studentName && (
              <p className="text-sm text-gray-400">{user.email}</p>
            )}
            <span className={`inline-block mt-1 text-xs font-medium px-2.5 py-0.5 rounded-full ${roleBadge}`}>
              {roleLabel}
            </span>
          </div>
        </div>

        {user.role === "student" && (
          <div className="grid grid-cols-2 gap-3 pt-2 border-t border-gray-100">
            <div className="bg-gray-50 rounded-xl p-3 text-center">
              <p className="text-2xl font-bold text-gray-900">{enrollmentCount}</p>
              <p className="text-xs text-gray-500 mt-0.5">курсов записано</p>
            </div>
            <div className="bg-gray-50 rounded-xl p-3 text-center">
              <p className="text-2xl font-bold text-gray-900">#{user.studentId}</p>
              <p className="text-xs text-gray-500 mt-0.5">ID студента</p>
            </div>
          </div>
        )}
      </div>

      <form action={logout}>
        <button className="w-full py-2.5 rounded-xl border border-red-200 text-red-600 text-sm font-semibold hover:bg-red-50 transition-colors">
          Выйти из аккаунта
        </button>
      </form>
    </div>
  );
}
