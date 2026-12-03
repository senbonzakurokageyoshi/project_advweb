import Link from "next/link";

export default function NotFound() {
  return (
    <section className="flex flex-col items-center justify-center text-center py-20 gap-6">
      <h1 className="text-5xl font-bold text-gray-300">404</h1>
      <h2 className="text-2xl font-semibold text-gray-700">Курс не найден</h2>
      <p className="text-gray-500">
        Такого курса не существует или он был удалён.
      </p>
      <Link
        href="/courses"
        className="px-5 py-2.5 bg-blue-600 hover:bg-blue-700 text-white font-medium rounded-lg transition-colors"
      >
        Вернуться к списку курсов
      </Link>
    </section>
  ); 
}
