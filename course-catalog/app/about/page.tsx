export default function About() {
  return (
    <section className="max-w-2xl mx-auto py-10">
      <h1 className="text-3xl font-bold text-gray-900 mb-6">О проекте</h1>
      <p className="text-gray-600 mb-4">
        Этот каталог курсов создан в рамках дисциплины{" "}
        <strong>Advanced Web Technologies</strong> как семестровый проект. Он
        демонстрирует возможности Next.js 16 App Router: Server Components,
        динамические маршруты и Client Components для интерактивных элементов.
      </p>
      <p className="text-gray-600 mb-4">
        Данные о курсах пока берутся из mock-файла{" "}
        <code className="bg-gray-100 px-1 rounded">lib/courses.ts</code>. В
        следующих лабораторных работах будет подключён реальный бэкенд на
        FastAPI.
      </p>
      <p className="text-gray-600">
        Проект будет расширяться каждую неделю: аутентификация, работа с базой
        данных и полноценный REST API появятся в следующих итерациях.
      </p>
    </section>
  );
}
