import { cookies } from "next/headers";
import Link from "next/link";

// Серверный компонент: читает куку и решает что показать.
// Не проверяет подпись токена — это делает verifySession() на защищённых страницах.
export default async function AuthButton() {
  const cookieStore = await cookies();
  const hasSession = cookieStore.has("session");

  if (hasSession) {
    return (
      <Link
        href="/account"
        className="px-3 py-2 rounded bg-blue-600 text-white text-sm font-semibold hover:bg-blue-700 transition-colors"
      >
        Account
      </Link>
    );
  }

  return (
    <Link
      href="/login"
      className="px-3 py-2 rounded border border-blue-600 text-blue-600 text-sm font-semibold hover:bg-blue-50 transition-colors"
    >
      Log in
    </Link>
  );
}
