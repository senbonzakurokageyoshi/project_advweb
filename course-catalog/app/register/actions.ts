"use server";

import { redirect } from "next/navigation";
import { API_URL } from "@/lib/api";
import { saveToken } from "@/lib/session";

export type RegisterState =
  | {
      error?: string;
      errors?: Record<string, string>;
      fields?: Record<string, string>;
    }
  | undefined;

export async function register(
  _prev: RegisterState,
  formData: FormData,
): Promise<RegisterState> {
  const name = String(formData.get("name") ?? "").trim();
  const email = String(formData.get("email") ?? "").trim();
  const password = String(formData.get("password") ?? "");

  const fields = { name, email };

  // Client-side-style validation before hitting the API
  const errors: Record<string, string> = {};
  if (name.length < 2) errors.name = "Имя должно быть не менее 2 символов";
  if (!email.includes("@")) errors.email = "Введите корректный e-mail";
  if (password.length < 15) errors.password = "Пароль должен быть не менее 15 символов";
  if (password.length > 128) errors.password = "Пароль не должен превышать 128 символов";

  if (Object.keys(errors).length > 0) {
    return { errors, fields };
  }

  const res = await fetch(`${API_URL}/auth/register`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ name, email, password }),
    cache: "no-store",
  });

  if (res.status === 409) {
    return { error: "Этот e-mail уже зарегистрирован", fields };
  }

  if (res.status === 422) {
    const body = await res.json();
    const apiErrors: Record<string, string> = {};
    for (const e of body.errors ?? []) {
      apiErrors[e.field] = e.message;
    }
    return { errors: apiErrors, fields };
  }

  if (!res.ok) {
    // Try to extract a readable message from Problem Details
    try {
      const body = await res.json();
      const msg = body.detail ?? body.title ?? "Ошибка сервера, попробуйте позже";
      return { error: msg, fields };
    } catch {
      return { error: "Ошибка сервера, попробуйте позже", fields };
    }
  }

  // Auto-login after registration: get a token
  const loginRes = await fetch(`${API_URL}/auth/login`, {
    method: "POST",
    body: new URLSearchParams({ username: email, password }),
    cache: "no-store",
  });

  if (loginRes.ok) {
    const { access_token } = await loginRes.json();
    await saveToken(access_token, 15 * 60);
  }

  redirect("/my-courses");
}
