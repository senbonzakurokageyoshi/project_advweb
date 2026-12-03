import { verifySession } from "@/lib/dal";
import { readToken } from "@/lib/session";
import Link from "next/link";

const API_URL = process.env.API_URL ?? "http://localhost:8000";

const LEVEL_BADGE: Record<string, string> = {
  beginner: "bg-green-100 text-green-700",
  intermediate: "bg-yellow-100 text-yellow-700",
  advanced: "bg-red-100 text-red-700",
};

type FavoriteItem = {
  courseId: string;
  title: string;
  level: string;
  credits: number;
  likes: number;
};

export default async function FavoritesPage() {
  await verifySession();
  const token = await readToken();

  let favorites: FavoriteItem[] = [];
  if (token) {
    try {
      const res = await fetch(`${API_URL}/favorites`, {
        headers: { Authorization: `Bearer ${token}` },
        cache: "no-store",
      });
      if (res.ok) favorites = await res.json();
    } catch {}
  }

  return (
    <div className="max-w-2xl mx-auto py-6 space-y-6">
      <h1 className="text-2xl font-bold">Избранное</h1>

      {favorites.length === 0 ? (
        <div className="text-center py-16 text-gray-500">
          <p className="text-4xl mb-4">☆</p>
          <p className="mb-4">Вы ещё не добавили курсы в избранное.</p>
          <Link
            href="/courses"
            className="text-blue-600 hover:underline font-medium"
          >
            Перейти в каталог →
          </Link>
        </div>
      ) : (
        <ul className="space-y-3">
          {favorites.map((f) => (
            <li
              key={f.courseId}
              className="bg-white border border-gray-200 rounded-xl p-4 flex items-center justify-between gap-4 shadow-sm"
            >
              <div>
                <Link
                  href={`/courses/${f.courseId}`}
                  className="font-semibold text-gray-900 hover:text-blue-600"
                >
                  {f.title}
                </Link>
                <div className="flex gap-2 mt-1 text-xs">
                  <span
                    className={`px-2 py-0.5 rounded-full font-medium ${
                      LEVEL_BADGE[f.level] ?? "bg-gray-100 text-gray-600"
                    }`}
                  >
                    {f.level}
                  </span>
                  <span className="text-gray-500">{f.credits} кр.</span>
                  <span className="text-gray-400">❤ {f.likes}</span>
                </div>
              </div>
              <Link
                href={`/courses/${f.courseId}`}
                className="text-sm text-blue-600 hover:underline shrink-0"
              >
                Открыть →
              </Link>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
