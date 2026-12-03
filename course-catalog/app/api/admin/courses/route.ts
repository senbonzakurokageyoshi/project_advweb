import { NextRequest, NextResponse } from "next/server";
import { readToken } from "@/lib/session";

const API_URL = process.env.API_URL!;
const FRONTEND_ORIGIN = process.env.FRONTEND_ORIGIN ?? "http://localhost:3000";

function checkOrigin(req: NextRequest) {
  const origin = req.headers.get("origin");
  if (origin && origin !== FRONTEND_ORIGIN) return false;
  return true;
}

export async function POST(req: NextRequest) {
  if (!checkOrigin(req)) return NextResponse.json({ error: "Forbidden" }, { status: 403 });
  const token = await readToken();
  if (!token) return NextResponse.json({ error: "Not authenticated" }, { status: 401 });

  const body = await req.json();
  const res = await fetch(`${API_URL}/courses`, {
    method: "POST",
    headers: { "Content-Type": "application/json", Authorization: `Bearer ${token}` },
    body: JSON.stringify(body),
    cache: "no-store",
  });
  const data = await res.json();
  return NextResponse.json(data, { status: res.status });
}
