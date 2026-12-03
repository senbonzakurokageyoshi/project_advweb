"use client";

import { useActionState } from "react";
import { register } from "./actions";
import Link from "next/link";

export default function RegisterPage() {
  const [state, action, pending] = useActionState(register, undefined);

  return (
    <main className="mx-auto max-w-sm p-6">
      <h1 className="text-2xl font-bold mb-1">Регистрация</h1>
      <p className="text-sm text-gray-500 mb-4">
        Уже есть аккаунт?{" "}
        <Link href="/login" className="text-blue-600 hover:underline">
          Войти
        </Link>
      </p>

      <form action={action} className="flex flex-col gap-3">
        <div className="flex flex-col gap-1">
          <label htmlFor="name" className="text-sm font-medium">
            Имя
          </label>
          <input
            id="name"
            name="name"
            type="text"
            autoComplete="name"
            required
            minLength={2}
            defaultValue={state?.fields?.name}
            className="rounded border border-gray-300 px-3 py-2 focus:outline-none focus:ring-2 focus:ring-blue-500"
          />
          {state?.errors?.name && (
            <p role="alert" className="text-sm text-red-600">
              {state.errors.name}
            </p>
          )}
        </div>

        <div className="flex flex-col gap-1">
          <label htmlFor="email" className="text-sm font-medium">
            E-mail
          </label>
          <input
            id="email"
            name="email"
            type="email"
            autoComplete="email"
            required
            defaultValue={state?.fields?.email}
            className="rounded border border-gray-300 px-3 py-2 focus:outline-none focus:ring-2 focus:ring-blue-500"
          />
          {state?.errors?.email && (
            <p role="alert" className="text-sm text-red-600">
              {state.errors.email}
            </p>
          )}
        </div>

        <div className="flex flex-col gap-1">
          <label htmlFor="password" className="text-sm font-medium">
            Пароль
          </label>
          <input
            id="password"
            name="password"
            type="password"
            autoComplete="new-password"
            required
            minLength={15}
            className="rounded border border-gray-300 px-3 py-2 focus:outline-none focus:ring-2 focus:ring-blue-500"
          />
          <p className="text-xs text-gray-400">Минимум 15 символов</p>
          {state?.errors?.password && (
            <p role="alert" className="text-sm text-red-600">
              {state.errors.password}
            </p>
          )}
        </div>

        {state?.error && (
          <p role="alert" className="text-sm text-red-600 bg-red-50 rounded p-2">
            {state.error}
          </p>
        )}

        <button
          disabled={pending}
          className="rounded bg-blue-600 px-4 py-2 text-white font-semibold hover:bg-blue-700 disabled:opacity-50 transition-colors"
        >
          {pending ? "Регистрация…" : "Зарегистрироваться"}
        </button>
      </form>
    </main>
  );
}
