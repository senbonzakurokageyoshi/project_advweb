"use client";

import { useState } from "react";
import Link from "next/link";

type SearchResult = { courseId: string; title: string; score: number };
type RecommendItem = { courseId: string; reason: string };
type Source = { courseId: string; title: string; score: number };

export default function AssistantClient() {
  // Search
  const [searchQuery, setSearchQuery] = useState("");
  const [searchResults, setSearchResults] = useState<SearchResult[]>([]);
  const [searchLoading, setSearchLoading] = useState(false);
  const [searchError, setSearchError] = useState("");

  // Recommend
  const [interests, setInterests] = useState("");
  const [recommendations, setRecommendations] = useState<RecommendItem[]>([]);
  const [recommendLoading, setRecommendLoading] = useState(false);
  const [recommendError, setRecommendError] = useState("");

  // Ask
  const [question, setQuestion] = useState("");
  const [answer, setAnswer] = useState("");
  const [sources, setSources] = useState<Source[]>([]);
  const [askLoading, setAskLoading] = useState(false);
  const [askError, setAskError] = useState("");

  async function handleSearch(e: React.FormEvent) {
    e.preventDefault();
    if (searchQuery.trim().length < 2) return;
    setSearchLoading(true);
    setSearchError("");
    setSearchResults([]);
    const res = await fetch(
      `/api/search?q=${encodeURIComponent(searchQuery)}&limit=5`,
    );
    setSearchLoading(false);
    if (res.ok) {
      setSearchResults(await res.json());
    } else {
      const d = await res.json().catch(() => ({}));
      setSearchError(d.detail ?? "Ошибка поиска");
    }
  }

  async function handleRecommend(e: React.FormEvent) {
    e.preventDefault();
    if (interests.trim().length < 3) return;
    setRecommendLoading(true);
    setRecommendError("");
    setRecommendations([]);
    const res = await fetch("/api/ai/recommend", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ interests }),
    });
    setRecommendLoading(false);
    if (res.ok) {
      const data = await res.json();
      setRecommendations(data.recommendations ?? []);
    } else {
      const d = await res.json().catch(() => ({}));
      setRecommendError(d.detail ?? "Ошибка рекомендаций");
    }
  }

  async function handleAsk(e: React.FormEvent) {
    e.preventDefault();
    if (question.trim().length < 3) return;
    setAskLoading(true);
    setAskError("");
    setAnswer("");
    setSources([]);
    const res = await fetch("/api/ai/ask", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ question }),
    });
    setAskLoading(false);
    if (res.ok) {
      const data = await res.json();
      setAnswer(data.answer);
      setSources(data.sources ?? []);
    } else {
      const d = await res.json().catch(() => ({}));
      setAskError(d.detail ?? "Ошибка запроса");
    }
  }

  return (
    <div className="max-w-2xl mx-auto space-y-10 py-6">
      <h1 className="text-3xl font-bold">AI Ассистент</h1>

      {/* ── Semantic Search ─────────────────────────────────────── */}
      <section className="space-y-3">
        <h2 className="text-xl font-semibold">Поиск по смыслу</h2>
        <form onSubmit={handleSearch} className="flex gap-2">
          <input
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            placeholder="Например: машинное обучение для веба"
            minLength={2}
            required
            className="flex-1 rounded border border-gray-300 px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
          />
          <button
            type="submit"
            disabled={searchLoading}
            className="px-4 py-2 bg-blue-600 text-white text-sm rounded hover:bg-blue-700 disabled:opacity-50"
          >
            {searchLoading ? "…" : "Найти"}
          </button>
        </form>
        {searchError && <p role="alert" className="text-sm text-red-600">{searchError}</p>}
        {searchResults.length === 0 && !searchLoading && searchQuery && !searchError && (
          <p className="text-sm text-gray-500">Курсов не найдено</p>
        )}
        {searchResults.map((r) => (
          <div key={r.courseId} className="flex justify-between items-center border border-gray-200 rounded-lg px-4 py-3 bg-white">
            <Link href={`/courses/${r.courseId}`} className="font-medium text-blue-600 hover:underline">
              {r.title}
            </Link>
            <span className="text-xs text-gray-400">схожесть {(r.score * 100).toFixed(0)}%</span>
          </div>
        ))}
      </section>

      {/* ── Recommendations ────────────────────────────────────── */}
      <section className="space-y-3">
        <h2 className="text-xl font-semibold">Рекомендации</h2>
        <form onSubmit={handleRecommend} className="flex gap-2">
          <input
            value={interests}
            onChange={(e) => setInterests(e.target.value)}
            placeholder="Опишите ваши интересы…"
            minLength={3}
            required
            className="flex-1 rounded border border-gray-300 px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
          />
          <button
            type="submit"
            disabled={recommendLoading}
            className="px-4 py-2 bg-blue-600 text-white text-sm rounded hover:bg-blue-700 disabled:opacity-50"
          >
            {recommendLoading ? "…" : "Рекомендовать"}
          </button>
        </form>
        {recommendError && <p role="alert" className="text-sm text-red-600">{recommendError}</p>}
        {recommendations.map((r) => (
          <div key={r.courseId} className="border border-gray-200 rounded-lg px-4 py-3 bg-white space-y-1">
            <Link href={`/courses/${r.courseId}`} className="font-medium text-blue-600 hover:underline">
              {r.courseId}
            </Link>
            <p className="text-sm text-gray-600">{r.reason}</p>
          </div>
        ))}
      </section>

      {/* ── Ask ────────────────────────────────────────────────── */}
      <section className="space-y-3">
        <h2 className="text-xl font-semibold">Вопрос по каталогу</h2>
        <form onSubmit={handleAsk} className="flex gap-2">
          <input
            value={question}
            onChange={(e) => setQuestion(e.target.value)}
            placeholder="Какой курс подходит для изучения баз данных?"
            minLength={3}
            required
            className="flex-1 rounded border border-gray-300 px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
          />
          <button
            type="submit"
            disabled={askLoading}
            className="px-4 py-2 bg-blue-600 text-white text-sm rounded hover:bg-blue-700 disabled:opacity-50"
          >
            {askLoading ? "…" : "Спросить"}
          </button>
        </form>
        {askError && <p role="alert" className="text-sm text-red-600">{askError}</p>}
        {answer && (
          <div className="border border-gray-200 rounded-lg px-4 py-3 bg-white space-y-3">
            <p className="text-gray-800">{answer}</p>
            {sources.length > 0 && (
              <div className="space-y-1">
                <p className="text-xs text-gray-500 font-medium uppercase tracking-wide">Источники</p>
                {sources.map((s) => (
                  <div key={s.courseId} className="flex justify-between">
                    <Link href={`/courses/${s.courseId}`} className="text-sm text-blue-600 hover:underline">
                      {s.title}
                    </Link>
                    <span className="text-xs text-gray-400">{(s.score * 100).toFixed(0)}%</span>
                  </div>
                ))}
              </div>
            )}
          </div>
        )}
      </section>
    </div>
  );
}
