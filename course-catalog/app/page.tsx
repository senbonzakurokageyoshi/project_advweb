import Link from "next/link";

export default function Home() {
  return (
    <section className="flex flex-col items-center justify-center text-center py-20 gap-6">
      <h1 className="text-4xl font-bold text-gray-900">
        Добро пожаловать в Course Catalog
      </h1>
      <p className="text-gray-600 text-lg max-w-xl">
        Здесь собраны все курсы программы Advanced Web Technologies. Выбери
        интересующий курс и начни изучение.
      </p>
      <Link
        href="/courses"
        className="px-6 py-3 bg-blue-600 hover:bg-blue-700 text-white font-semibold rounded-lg transition-colors"
      >
        Просмотреть курсы
      </Link>
    </section>
  );
}
