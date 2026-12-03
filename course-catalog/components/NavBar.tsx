"use client";

import { usePathname } from "next/navigation";
import Link from "next/link";

const links = [
  { href: "/courses",    label: "Курсы",        public: true  },
  { href: "/my-courses", label: "Мои курсы",    public: false },
  { href: "/favorites",  label: "Избранное",    public: false },
  { href: "/assistant",  label: "AI Ассистент", public: false },
];

export default function NavBar({ isLoggedIn = false, isAdmin = false }: {
  isLoggedIn?: boolean;
  isAdmin?: boolean;
}) {
  const pathname = usePathname();
  const visible = links.filter((l) => l.public || isLoggedIn);

  return (
    <nav className="flex flex-wrap gap-1">
      {visible.map(({ href, label }) => (
        <Link
          key={href}
          href={href}
          className={`px-3 py-2 rounded text-sm hover:bg-slate-100 hover:text-blue-600 transition-colors ${
            pathname.startsWith(href) ? "text-blue-600 font-semibold" : "text-gray-600"
          }`}
        >
          {label}
        </Link>
      ))}
      {isAdmin && (
        <Link
          href="/admin/courses"
          className={`px-3 py-2 rounded text-sm hover:bg-slate-100 hover:text-blue-600 transition-colors ${
            pathname.startsWith("/admin") ? "text-blue-600 font-semibold" : "text-gray-600"
          }`}
        >
          Админ
        </Link>
      )}
    </nav>
  );
}
