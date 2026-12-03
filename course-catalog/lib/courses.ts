import { API_URL } from "@/lib/api";

export type Course = {
  id: string;
  title: string;
  description: string;
  credits: number;
  isElective: boolean;
  likes: number;
  level: string;
  lessonCount: number;
  durationSeconds: number;
  enrolledCount: number;
  userLiked?: boolean;
};

export type Lesson = {
  id: number;
  courseId: string;
  position: number;
  title: string;
  durationSeconds: number;
  isPreview: boolean;
  description?: string;
  hasVideo?: boolean;
  videoType?: string;
  videoSize?: number;
};

export type LessonDetail = Lesson & {
  description: string;
  hasVideo: boolean;
};

export type Progress = {
  completedLessonIds: number[];
  completedLessons: number;
  totalLessons: number;
  percent: number;
  nextLessonId: number | null;
};

export async function getCourses(params?: {
  level?: string;
  isElective?: boolean;
  sort?: string;
  page?: number;
  pageSize?: number;
}): Promise<{ courses: Course[]; total: number }> {
  const q = new URLSearchParams();
  if (params?.level) q.set("level", params.level);
  if (params?.isElective !== undefined) q.set("is_elective", String(params.isElective));
  if (params?.sort) q.set("sort", params.sort);
  if (params?.page) q.set("page", String(params.page));
  if (params?.pageSize) q.set("page_size", String(params.pageSize));

  const res = await fetch(`${API_URL}/courses?${q}`, { cache: "no-store" });
  if (!res.ok) throw new Error(`API error: ${res.status}`);
  const total = Number(res.headers.get("x-total-count") ?? "0");
  return { courses: await res.json(), total };
}

export async function getCourse(id: string, token?: string): Promise<Course | null> {
  const headers: Record<string, string> = {};
  if (token) headers["Authorization"] = `Bearer ${token}`;
  const res = await fetch(`${API_URL}/courses/${id}`, {
    headers,
    cache: "no-store",
  });
  if (res.status === 404) return null;
  if (!res.ok) throw new Error(`API error: ${res.status}`);
  return res.json();
}

export async function getLessons(courseId: string, token?: string): Promise<Lesson[]> {
  const headers: Record<string, string> = {};
  if (token) headers["Authorization"] = `Bearer ${token}`;
  const res = await fetch(`${API_URL}/courses/${courseId}/lessons`, {
    headers,
    cache: "no-store",
  });
  if (!res.ok) return [];
  return res.json();
}

export async function getLesson(
  lessonId: number,
  token: string,
): Promise<LessonDetail | null> {
  const res = await fetch(`${API_URL}/lessons/${lessonId}`, {
    headers: { Authorization: `Bearer ${token}` },
    cache: "no-store",
  });
  if (res.status === 404) return null;
  if (!res.ok) throw new Error(`API error: ${res.status}`);
  return res.json();
}

export async function getProgress(courseId: string, token: string): Promise<Progress> {
  const res = await fetch(`${API_URL}/courses/${courseId}/progress`, {
    headers: { Authorization: `Bearer ${token}` },
    cache: "no-store",
  });
  if (!res.ok)
    return { completedLessonIds: [], completedLessons: 0, totalLessons: 0, percent: 0, nextLessonId: null };
  return res.json();
}
