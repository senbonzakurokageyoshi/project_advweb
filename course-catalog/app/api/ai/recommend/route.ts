import { NextRequest, NextResponse } from "next/server";
import { readToken } from "@/lib/session";

const API_URL = process.env.API_URL!;

export async function POST(req: NextRequest) {
  const token = await readToken();
  if (!token) return NextResponse.json({ error: "Not authenticated" }, { status: 401 });

  const body = await req.json();
  const res = await fetch(`${API_URL}/ai/recommend`, {
    method: "POST",
    headers: { "Content-Type": "application/json", Authorization: `Bearer ${token}` },
    body: JSON.stringify(body),
    cache: "no-store",
  });
  const data = await res.json();
  return NextResponse.json(data, { status: res.status });
}
