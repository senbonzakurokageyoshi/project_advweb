import { NextRequest, NextResponse } from "next/server";
import { readToken } from "@/lib/session";

const API_URL = process.env.API_URL!;
const FRONTEND_ORIGIN = process.env.FRONTEND_ORIGIN ?? "http://localhost:3000";

export async function GET(
  req: NextRequest,
  { params }: { params: Promise<{ id: string }> },
) {
  const { id } = await params;
  const token = await readToken();
  if (!token) {
    return NextResponse.json({ error: "Not authenticated" }, { status: 401 });
  }

  const headers: Record<string, string> = {
    Authorization: `Bearer ${token}`,
  };
  const range = req.headers.get("range");
  if (range) headers["Range"] = range;

  const res = await fetch(`${API_URL}/lessons/${id}/video`, {
    headers,
    cache: "no-store",
  });

  // Stream the response back with the same headers
  const responseHeaders = new Headers();
  for (const key of ["content-type", "content-range", "accept-ranges", "content-length", "cache-control", "x-content-type-options"]) {
    const val = res.headers.get(key);
    if (val) responseHeaders.set(key, val);
  }

  return new NextResponse(res.body, {
    status: res.status,
    headers: responseHeaders,
  });
}

export async function PUT(
  req: NextRequest,
  { params }: { params: Promise<{ id: string }> },
) {
  // CSRF check
  const origin = req.headers.get("origin");
  if (origin && origin !== FRONTEND_ORIGIN) {
    return NextResponse.json({ error: "Forbidden" }, { status: 403 });
  }

  const { id } = await params;
  const token = await readToken();
  if (!token) {
    return NextResponse.json({ error: "Not authenticated" }, { status: 401 });
  }

  const contentType = req.headers.get("content-type") ?? "application/octet-stream";

  const res = await fetch(`${API_URL}/lessons/${id}/video`, {
    method: "PUT",
    headers: {
      Authorization: `Bearer ${token}`,
      "Content-Type": contentType,
    },
    // Stream body directly to API — do not buffer in memory
    body: req.body,
    // @ts-expect-error — Next.js supports duplex in fetch
    duplex: "half",
    cache: "no-store",
  });

  const data = await res.json().catch(() => ({}));
  return NextResponse.json(data, { status: res.status });
}
