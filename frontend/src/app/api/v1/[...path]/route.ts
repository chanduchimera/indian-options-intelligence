import { NextRequest, NextResponse } from "next/server";
import {
  clearAuthCookies,
  currentUser,
  isAdmin,
  login,
  register,
} from "@/lib/server/auth";
import {
  evaluate,
  exitCall,
  getCall,
  listCalls,
  listCompletedCalls,
  listPacks,
  monitorCall,
  overview,
  refreshLivePack,
  updatePack,
} from "@/lib/server/setup1";
import { computeCpr, kiteStatusFromEnv } from "@/lib/server/research";
import { ensureSeeded, getStore, publicUser, trimStore } from "@/lib/server/store";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";

type Ctx = { params: Promise<{ path: string[] }> };

function json(data: unknown, status = 200) {
  return NextResponse.json(data, { status });
}

function unauthorized() {
  return json({ detail: "Not authenticated" }, 401);
}

function forbidden() {
  return json({ detail: "Admin role required" }, 403);
}

async function requireUser() {
  return currentUser();
}

async function requireAdmin() {
  const user = await currentUser();
  if (!user) return null;
  if (!isAdmin(user)) return "forbidden" as const;
  return user;
}

function webhookAuthorized(req: NextRequest): boolean {
  const expected = (process.env.APP_WEBHOOK_TOKEN || "").trim();
  if (!expected) return false; // disabled until a secret is bound
  const got = req.headers.get("x-ioi-token") || "";
  return got.length > 0 && got === expected;
}

async function handle(req: NextRequest, path: string[]) {
  await ensureSeeded();
  const joined = path.join("/");
  const url = new URL(req.url);
  const method = req.method.toUpperCase();
  // Auth
  if (joined === "auth/login" && method === "POST") {
    const body = await req.json();
    const result = await login(String(body.email || ""), String(body.password || ""));
    if (result && "error" in result) return json({ detail: result.error }, 429);
    if (!result) return json({ detail: "Invalid email or password" }, 401);
    return json(result);
  }
  if (joined === "auth/register" && method === "POST") {
    try {
      const body = await req.json();
      const user = await register(String(body.email || ""), String(body.password || ""), body.full_name);
      return json(user, 201);
    } catch (e) {
      return json({ detail: e instanceof Error ? e.message : "Register failed" }, 403);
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

  // Market pack — reads for any signed-in user; writes admin-only
  if (joined === "market-pack" && method === "GET") {
    if (!(await requireUser())) return unauthorized();
    return json({
      packs: await listPacks(),
      label: "paper_market_pack",
      notes: ["OI/VIX paper pack powers Setup 1 until a licensed broker feed is connected."],
    });
  }
  if (joined.startsWith("market-pack/") && method === "PATCH") {
    const admin = await requireAdmin();
    if (admin === null) return unauthorized();
    if (admin === "forbidden") return forbidden();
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
    const admin = await requireAdmin();
    if (admin === null) return unauthorized();
    if (admin === "forbidden") return forbidden();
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
    if (!webhookAuthorized(req)) {
      return json({ detail: "Webhook disabled or invalid token" }, 401);
    }
    const body = await req.json().catch(() => ({}));
    const raw = String(body.instrument || body.symbol || "NIFTY").toUpperCase();
    const instrument = raw.includes("BANK") ? "BANKNIFTY" : raw.includes("SENSEX") ? "SENSEX" : "NIFTY";
    const last_price = Number(body.last_price ?? body.price ?? body.close);
    if (!last_price || last_price <= 0) return json({ detail: "last_price required" }, 400);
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
    const result = await evaluate(instrument, scenario);
    trimStore();
    return json(result);
  }
  if (joined === "setup1/calls" && method === "GET") {
    if (!(await requireUser())) return unauthorized();
    return json(await listCalls());
  }
  if (joined === "setup1/calls/active" && method === "GET") {
    if (!(await requireUser())) return unauthorized();
    const calls = await listCalls();
    return json(calls.filter((c) => !["closed", "stop_hit", "target_hit"].includes(String(c.status))));
  }
  if (joined === "setup1/calls/completed" && method === "GET") {
    if (!(await requireUser())) return unauthorized();
    return json(await listCompletedCalls());
  }
  if (joined === "setup1/live-quote" && method === "GET") {
    if (!(await requireUser())) return unauthorized();
    const instrument = url.searchParams.get("instrument") || "NIFTY";
    const refreshed = await refreshLivePack(instrument);
    return json({
      instrument: refreshed.pack.instrument,
      last_price: refreshed.pack.last_price,
      vix: refreshed.pack.vix,
      quote_source: refreshed.quoteSource,
      live_quote: refreshed.liveQuote,
      live_vix: refreshed.liveVix,
    });
  }
  if (joined.startsWith("setup1/calls/") && method === "GET" && !joined.endsWith("/monitor") && !joined.endsWith("/exit")) {
    if (!(await requireUser())) return unauthorized();
    const id = joined.split("/")[2];
    const call = await getCall(id);
    if (!call) return json({ detail: "Call not found" }, 404);
    return json(call);
  }
  if (joined.startsWith("setup1/calls/") && joined.endsWith("/monitor") && method === "POST") {
    if (!(await requireUser())) return unauthorized();
    const id = joined.split("/")[2];
    const body = await req.json().catch(() => ({}));
    const premium = Number(body.premium);
    if (!Number.isFinite(premium) || premium <= 0) return json({ detail: "premium required" }, 400);
    const call = await monitorCall(id, premium);
    if (!call) return json({ detail: "Call not found" }, 404);
    return json({ ok: true, call, reason_immutable: true, events: call.events });
  }
  if (joined.startsWith("setup1/calls/") && joined.endsWith("/exit") && method === "POST") {
    if (!(await requireUser())) return unauthorized();
    const id = joined.split("/")[2];
    const body = await req.json().catch(() => ({}));
    const premium = Number(body.premium);
    if (!Number.isFinite(premium) || premium <= 0) return json({ detail: "premium required" }, 400);
    const call = await exitCall(id, premium, String(body.reason || "Manual paper exit"));
    if (!call) return json({ detail: "Call not found" }, 404);
    return json({ ok: true, call, reason_immutable: true, events: call.events });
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
    const kite = kiteStatusFromEnv();
    return json({
      providers: [
        { provider: "yahoo_finance_live", status: "ok", last_ok_at: new Date().toISOString(), last_error: null },
        { provider: "market_pack_oi", status: "ok", last_ok_at: new Date().toISOString(), last_error: null },
        {
          provider: "zerodha_kite_connect",
          status: kite.configured ? "configured" : "awaiting_credentials",
          last_ok_at: null,
          last_error: kite.configured ? null : "credentials_missing",
        },
      ],
      policy: {
        default_mode: "live_index_quotes_plus_pack_oi",
        index_source: "yahoo_finance",
        oi_source: "editable_market_pack",
        path_a: "kite_when_APP_KITE_secrets_present",
        nse_scraping: "forbidden",
        tradingview_scraping: "forbidden",
        orders: "paper_only",
      },
    });
  }
  if (joined === "kite/status" && method === "GET") {
    if (!(await requireUser())) return unauthorized();
    return json(kiteStatusFromEnv());
  }
  if (joined.startsWith("research/levels/") && method === "GET") {
    if (!(await requireUser())) return unauthorized();
    const index = joined.split("/")[2]?.toUpperCase();
    if (!["NIFTY", "BANKNIFTY", "SENSEX"].includes(index)) {
      return json({ detail: "index must be NIFTY|BANKNIFTY|SENSEX" }, 400);
    }
    const prevHigh = Number(url.searchParams.get("prev_high"));
    const prevLow = Number(url.searchParams.get("prev_low"));
    const prevClose = Number(url.searchParams.get("prev_close"));
    if (![prevHigh, prevLow, prevClose].every((n) => Number.isFinite(n) && n > 0)) {
      return json({ detail: "prev_high, prev_low, prev_close required" }, 400);
    }
    const cpr = computeCpr(prevHigh, prevLow, prevClose);
    return json({
      index,
      cpr,
      display: {
        previous_high: prevHigh,
        previous_low: prevLow,
        previous_close: prevClose,
        ...cpr,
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
