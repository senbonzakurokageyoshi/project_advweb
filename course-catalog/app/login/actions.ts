"use server";

import { redirect } from "next/navigation";
import { API_URL } from "@/lib/api";
import { saveToken } from "@/lib/session";

export type LoginState = { error?: string; email?: string } | undefined;

export async function login(
  _prev: LoginState,
  formData: FormData,
): Promise<LoginState> {
  const email = String(formData.get("email") ?? "").trim();
  const password = String(formData.get("password") ?? "");
  const next = String(formData.get("next") ?? "").trim();

  const res = await fetch(`${API_URL}/auth/login`, {
    method: "POST",
    body: new URLSearchParams({ username: email, password }),
    cache: "no-store",
  });

  if (res.status === 429) {
    return { error: "Слишком много попыток входа. Попробуйте позже.", email };
  }

  if (!res.ok) {
    return { error: "Неверный e-mail или пароль", email };
  }

  const { access_token } = await res.json();
  await saveToken(access_token, 15 * 60);

  // Redirect to `next` only if it's an internal path
  const safePath =
    next && next.startsWith("/") && !next.startsWith("//") ? next : "/my-courses";
  redirect(safePath);
}
