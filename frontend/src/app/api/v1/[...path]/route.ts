import { NextRequest, NextResponse } from "next/server";
import {
  clearAuthCookies,
  currentUser,
  login,
  register,
} from "@/lib/server/auth";
import {
  evaluate,
  getCall,
  listCalls,
  listPacks,
  overview,
  updatePack,
} from "@/lib/server/setup1";
import { ensureSeeded, getStore } from "@/lib/server/store";
import { publicUser } from "@/lib/server/store";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";

type Ctx = { params: Promise<{ path: string[] }> };

function json(data: unknown, status = 200) {
  return NextResponse.json(data, { status });
}

function unauthorized() {
  return json({ detail: "Not authenticated" }, 401);
}

async function requireUser() {
  const user = await currentUser();
  if (!user) return null;
  return user;
}

async function handle(req: NextRequest, path: string[]) {
  await ensureSeeded();
  const joined = path.join("/");
  const url = new URL(req.url);
  const method = req.method.toUpperCase();

  // Auth
  if (joined === "auth/login" && method === "POST") {
    const body = await req.json();
    const user = await login(String(body.email || ""), String(body.password || ""));
    if (!user) return json({ detail: "Invalid email or password" }, 401);
    return json(user);
  }
  if (joined === "auth/register" && method === "POST") {
    try {
      const body = await req.json();
      const user = await register(String(body.email || ""), String(body.password || ""), body.full_name);
      return json(user, 201);
    } catch (e) {
      return json({ detail: e instanceof Error ? e.message : "Register failed" }, 409);
    }
  }
  if (joined === "auth/logout" && method === "POST") {
    await clearAuthCookies();
    return json({ message: "logged out" });
  }
  if (joined === "auth/me" && method === "GET") {
    const user = await requireUser();
    if (!user) return unauthorized();
    return json(publicUser(user));
  }

  // Market pack
  if (joined === "market-pack" && method === "GET") {
    if (!(await requireUser())) return unauthorized();
    return json({
      packs: await listPacks(),
      label: "paper_market_pack",
      notes: ["OI/VIX paper pack powers Setup 1 until a licensed broker feed is connected."],
    });
  }
  if (joined.startsWith("market-pack/") && method === "PATCH") {
    if (!(await requireUser())) return unauthorized();
    const instrument = joined.split("/")[1];
    const body = await req.json();
    const pack = await updatePack(instrument, body);
    return json({ ok: true, pack });
  }

  // TradingView
  if (joined === "tradingview/symbols" && method === "GET") {
    return json({
      symbols: { NIFTY: "NSE:NIFTY", BANKNIFTY: "NSE:BANKNIFTY", SENSEX: "BSE:SENSEX" },
      mode: "temporary_check",
    });
  }
  if (joined === "tradingview/snapshots" && method === "GET") {
    if (!(await requireUser())) return unauthorized();
    return json({ snapshots: Array.from(getStore().snapshots.values()) });
  }
  if (joined === "tradingview/snapshots" && method === "POST") {
    if (!(await requireUser())) return unauthorized();
    const body = await req.json();
    const instrument = String(body.instrument || "NIFTY").toUpperCase();
    const snap = {
      instrument,
      symbol: body.symbol || `NSE:${instrument}`,
      last_price: Number(body.last_price),
      exchange_ts: body.exchange_ts || new Date().toISOString(),
      received_ts: new Date().toISOString(),
      source: "tradingview",
      note: body.note || "manual",
    };
    getStore().snapshots.set(instrument, snap);
    const pack = await updatePack(instrument, { last_price: snap.last_price });
    return json({ ok: true, snapshot: snap, pack });
  }
  if (joined === "tradingview/webhook" && method === "POST") {
    const body = await req.json().catch(() => ({}));
    const instrument = String(body.instrument || body.symbol || "NIFTY").toUpperCase().includes("BANK")
      ? "BANKNIFTY"
      : String(body.instrument || body.symbol || "NIFTY").toUpperCase().includes("SENSEX")
        ? "SENSEX"
        : "NIFTY";
    const last_price = Number(body.last_price ?? body.price ?? body.close);
    if (!last_price) return json({ detail: "last_price required" }, 400);
    getStore().snapshots.set(instrument, {
      instrument,
      symbol: body.symbol || instrument,
      last_price,
      received_ts: new Date().toISOString(),
      source: "tradingview",
    });
    await updatePack(instrument, { last_price });
    return json({ ok: true, instrument, last_price });
  }

  // Setup 1
  if (joined === "setup1/overview" && method === "GET") {
    if (!(await requireUser())) return unauthorized();
    const instrument = url.searchParams.get("instrument") || "NIFTY";
    const scenario = url.searchParams.get("scenario") || "bullish_trend";
    return json(await overview(instrument, scenario));
  }
  if (joined === "setup1/evaluate" && method === "POST") {
    if (!(await requireUser())) return unauthorized();
    const instrument = url.searchParams.get("instrument") || "NIFTY";
    const scenario = url.searchParams.get("scenario") || "bullish_trend";
    return json(await evaluate(instrument, scenario));
  }
  if (joined === "setup1/calls" && method === "GET") {
    if (!(await requireUser())) return unauthorized();
    return json(await listCalls());
  }
  if (joined === "setup1/calls/active" && method === "GET") {
    if (!(await requireUser())) return unauthorized();
    const calls = await listCalls();
    return json(calls.filter((c) => !["closed", "stopped", "target_hit"].includes(String(c.status))));
  }
  if (joined.startsWith("setup1/calls/") && method === "GET") {
    if (!(await requireUser())) return unauthorized();
    const id = joined.split("/")[2];
    const call = await getCall(id);
    if (!call) return json({ detail: "Call not found" }, 404);
    return json(call);
  }
  if (joined.startsWith("setup1/calls/") && joined.endsWith("/monitor") && method === "POST") {
    if (!(await requireUser())) return unauthorized();
    return json({ ok: true, message: "paper monitor accepted" });
  }
  if (joined.startsWith("setup1/calls/") && joined.endsWith("/exit") && method === "POST") {
    if (!(await requireUser())) return unauthorized();
    const id = joined.split("/")[2];
    const call = await getCall(id);
    if (call) call.status = "closed";
    return json({ ok: true, call });
  }
  if (joined === "setup1/no-trades" && method === "GET") {
    if (!(await requireUser())) return unauthorized();
    return json(getStore().noTrades);
  }
  if (joined === "setup1/alerts" && method === "GET") {
    if (!(await requireUser())) return unauthorized();
    return json(getStore().alerts);
  }
  if (joined === "setup1/strategy" && method === "GET") {
    if (!(await requireUser())) return unauthorized();
    return json({
      strategy_id: "setup1_regime_options",
      version: "1.0.0",
      name: "Market Regime Intelligence — Options Calls",
      is_active: true,
      params: {},
    });
  }
  if (joined === "setup1/data-health" && method === "GET") {
    if (!(await requireUser())) return unauthorized();
    return json({
      providers: [{ provider: "live", status: "ok", last_ok_at: new Date().toISOString(), last_error: null }],
      policy: {
        default_mode: "live_paper_market_pack",
        nse_scraping: "forbidden",
        tradingview_scraping: "forbidden",
      },
    });
  }
  if (joined === "setup1/backtest/fixture-report" && method === "GET") {
    if (!(await requireUser())) return unauthorized();
    return json({ status: "ok", note: "Fixture backtest available on the FastAPI backend locally." });
  }

  return json({ detail: `Not found: ${method} /api/v1/${joined}` }, 404);
}

export async function GET(req: NextRequest, ctx: Ctx) {
  return handle(req, (await ctx.params).path || []);
}
export async function POST(req: NextRequest, ctx: Ctx) {
  return handle(req, (await ctx.params).path || []);
}
export async function PATCH(req: NextRequest, ctx: Ctx) {
  return handle(req, (await ctx.params).path || []);
}
export async function PUT(req: NextRequest, ctx: Ctx) {
  return handle(req, (await ctx.params).path || []);
}
export async function DELETE(req: NextRequest, ctx: Ctx) {
  return handle(req, (await ctx.params).path || []);
}
