import "server-only";

export type LiveQuote = {
  instrument: string;
  symbol: string;
  last_price: number;
  exchange_ts: string;
  provider: "yahoo_finance";
  previous_close?: number;
  change_pct?: number;
};

export type LiveVix = {
  value: number;
  previous_close?: number;
  pct_change: number;
  direction: "up" | "down" | "flat";
  regime: "low" | "normal" | "elevated" | "spike";
  exchange_ts: string;
  provider: "yahoo_finance";
};

const SYMBOLS: Record<string, string> = {
  NIFTY: "^NSEI",
  BANKNIFTY: "^NSEBANK",
  SENSEX: "^BSESN",
};

const cache = new Map<string, { at: number; data: unknown }>();
const TTL_MS = 30_000;

async function yahooMeta(symbol: string): Promise<Record<string, unknown> | null> {
  const cached = cache.get(symbol);
  if (cached && Date.now() - cached.at < TTL_MS) return cached.data as Record<string, unknown>;

  const url = `https://query1.finance.yahoo.com/v8/finance/chart/${encodeURIComponent(symbol)}?interval=1m&range=1d`;
  const res = await fetch(url, {
    headers: { "User-Agent": "IndianOptionsIntelligence/1.0" },
    next: { revalidate: 30 },
  });
  if (!res.ok) return null;
  const body = (await res.json()) as {
    chart?: { result?: { meta?: Record<string, unknown> }[] };
  };
  const meta = body.chart?.result?.[0]?.meta || null;
  if (meta) cache.set(symbol, { at: Date.now(), data: meta });
  return meta;
}

function toIso(unixSec: unknown): string {
  const n = Number(unixSec);
  if (!Number.isFinite(n) || n <= 0) return new Date().toISOString();
  return new Date(n * 1000).toISOString();
}

function vixRegime(v: number): LiveVix["regime"] {
  if (v < 12) return "low";
  if (v < 20) return "normal";
  if (v < 28) return "elevated";
  return "spike";
}

export async function fetchLiveIndex(instrument: string): Promise<LiveQuote | null> {
  const key = instrument.toUpperCase();
  const symbol = SYMBOLS[key];
  if (!symbol) return null;
  try {
    const meta = await yahooMeta(symbol);
    if (!meta) return null;
    const last = Number(meta.regularMarketPrice);
    if (!Number.isFinite(last) || last <= 0) return null;
    const prev = Number(meta.chartPreviousClose ?? meta.previousClose);
    const change_pct =
      Number.isFinite(prev) && prev > 0 ? Number((((last - prev) / prev) * 100).toFixed(3)) : undefined;
    return {
      instrument: key,
      symbol,
      last_price: last,
      exchange_ts: toIso(meta.regularMarketTime),
      provider: "yahoo_finance",
      previous_close: Number.isFinite(prev) ? prev : undefined,
      change_pct,
    };
  } catch {
    return null;
  }
}

export async function fetchLiveVix(): Promise<LiveVix | null> {
  try {
    const meta = await yahooMeta("^INDIAVIX");
    if (!meta) return null;
    const value = Number(meta.regularMarketPrice);
    if (!Number.isFinite(value) || value <= 0) return null;
    const prev = Number(meta.chartPreviousClose ?? meta.previousClose);
    const pct_change =
      Number.isFinite(prev) && prev > 0 ? Number((((value - prev) / prev) * 100).toFixed(3)) : 0;
    return {
      value,
      previous_close: Number.isFinite(prev) ? prev : undefined,
      pct_change,
      direction: pct_change < 0 ? "down" : pct_change > 0 ? "up" : "flat",
      regime: vixRegime(value),
      exchange_ts: toIso(meta.regularMarketTime),
      provider: "yahoo_finance",
    };
  } catch {
    return null;
  }
}

export function formatIst(iso: string | Date | null | undefined): string {
  if (!iso) return "n/a";
  const d = typeof iso === "string" ? new Date(iso) : iso;
  if (Number.isNaN(d.getTime())) return "n/a";
  return new Intl.DateTimeFormat("en-IN", {
    timeZone: "Asia/Kolkata",
    day: "2-digit",
    month: "short",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
    second: "2-digit",
    hour12: true,
  }).format(d) + " IST";
}
