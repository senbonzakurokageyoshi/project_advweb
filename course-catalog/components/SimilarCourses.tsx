"use client";
import { useEffect, useState } from "react";
import Link from "next/link";

type Similar = {
  courseId: string;
  title: string;
  level: string;
  credits: number;
  score: number;
};

const LEVEL_BADGE: Record<string, string> = {
  beginner: "bg-green-100 text-green-700",
  intermediate: "bg-yellow-100 text-yellow-700",
  advanced: "bg-red-100 text-red-700",
};

export default function SimilarCourses({ courseId }: { courseId: string }) {
  const [items, setItems] = useState<Similar[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    fetch(`/api/courses/${courseId}/similar`)
      .then((r) => r.json())
      .then((d) => setItems(Array.isArray(d) ? d : []))
      .catch(() => {})
      .finally(() => setLoading(false));
  }, [courseId]);

  if (loading || items.length === 0) return null;

  return (
    <div className="mt-10">
      <h2 className="text-xl font-semibold mb-4">Похожие курсы</h2>
      <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
        {items.map((item) => (
          <Link
            key={item.courseId}
            href={`/courses/${item.courseId}`}
            className="border border-gray-200 rounded-xl p-4 bg-white hover:shadow-md transition-shadow"
          >
            <p className="font-medium text-gray-900 hover:text-blue-600">
              {item.title}
            </p>
            <div className="flex gap-2 mt-2 text-xs">
              <span
                className={`px-2 py-0.5 rounded-full font-medium ${
                  LEVEL_BADGE[item.level] ?? "bg-gray-100 text-gray-600"
                }`}
              >
                {item.level}
              </span>
              <span className="text-gray-500">{item.credits} кр.</span>
            </div>
          </Link>
        ))}
      </div>
    </div>
  );
}
