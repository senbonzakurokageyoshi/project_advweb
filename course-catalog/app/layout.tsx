import type { Metadata } from "next";
import "./globals.css";
import { Geist } from "next/font/google";
import { cn } from "@/lib/utils";
import NavBar from "@/components/NavBar";
import Link from "next/link";
import { readToken } from "@/lib/session";

const geist = Geist({ subsets: ["latin"], variable: "--font-sans" });

export const metadata: Metadata = {
  title: "Course Catalog",
  description: "Каталог учебных курсов — Advanced Web Technologies",
};

async function getSessionInfo() {
  try {
    const token = await readToken();
    if (!token) return { isLoggedIn: false, isAdmin: false, initials: null };
    const res = await fetch(`${process.env.API_URL}/me`, {
      headers: { Authorization: `Bearer ${token}` },
      cache: "no-store",
    });
    if (!res.ok) return { isLoggedIn: false, isAdmin: false, initials: null };
    const user = await res.json();
    const initials = (user.email as string).slice(0, 2).toUpperCase();
    return { isLoggedIn: true, isAdmin: user.role === "admin", initials };
  } catch {
    return { isLoggedIn: false, isAdmin: false, initials: null };
  }
}

export default async function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  const { isLoggedIn, isAdmin, initials } = await getSessionInfo();

  return (
    <html lang="ru" className={cn("font-sans", geist.variable)}>
      <body className="min-h-screen bg-gray-50 text-gray-900">
        <header className="bg-white border-b border-gray-200 sticky top-0 z-10">
          <div className="max-w-5xl mx-auto px-6 py-3 flex items-center justify-between gap-4">
            <Link href="/" className="font-bold text-xl text-blue-600 shrink-0">
              Course Catalog
            </Link>

            <NavBar isLoggedIn={isLoggedIn} isAdmin={isAdmin} />

            <div className="shrink-0">
              {isLoggedIn ? (
                /* Avatar circle → goes to /account */
                <Link
                  href="/account"
                  title="Аккаунт"
                  className="w-9 h-9 rounded-full bg-blue-600 hover:bg-blue-700 flex items-center justify-center text-white text-sm font-bold transition-colors"
                >
                  {initials}
                </Link>
              ) : (
                <div className="flex gap-2">
                  <Link
                    href="/login"
                    className="px-3 py-1.5 rounded-lg border border-blue-600 text-blue-600 text-sm font-semibold hover:bg-blue-50 transition-colors"
                  >
                    Войти
                  </Link>
                  <Link
                    href="/register"
                    className="px-3 py-1.5 rounded-lg bg-blue-600 text-white text-sm font-semibold hover:bg-blue-700 transition-colors"
                  >
                    Регистрация
                  </Link>
                </div>
              )}
            </div>
          </div>
        </header>

        <main className="max-w-5xl mx-auto px-6 py-10">{children}</main>

        <footer className="border-t border-gray-200 mt-16">
          <div className="max-w-5xl mx-auto px-6 py-6 text-sm text-gray-400 text-center">
            Advanced Web Technologies · Course Catalog
          </div>
        </footer>
      </body>
    </html>
  );
}
