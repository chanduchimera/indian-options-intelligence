import { NextResponse } from "next/server";

export const dynamic = "force-dynamic";

export async function GET() {
  return NextResponse.json({
    status: "ok",
    service: "indian-options-intelligence",
    milestone: 1,
    mode: "live_paper",
  });
}
