import { NextRequest, NextResponse } from "next/server";

const API_URL = process.env.API_URL ?? "http://localhost:8000";

export async function GET(
  _req: NextRequest,
  { params }: { params: Promise<{ id: string }> }
) {
  const { id } = await params;
  const res = await fetch(`${API_URL}/courses/${id}/similar?limit=4`, {
    cache: "no-store",
  });
  const data = await res.json().catch(() => []);
  return NextResponse.json(Array.isArray(data) ? data : []);
}
