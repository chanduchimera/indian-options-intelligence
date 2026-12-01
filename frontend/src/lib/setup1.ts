import { apiBase } from "@/lib/clientBase";

async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  const res = await fetch(`${apiBase()}${path}`, {
    ...init,
    credentials: "include",
    headers: { "Content-Type": "application/json", ...(init.headers || {}) },
  });
  if (!res.ok) {
    let detail = res.statusText;
    try {
      const body = await res.json();
      detail = body.detail || JSON.stringify(body);
    } catch {
      /* ignore */
    }
    throw new Error(typeof detail === "string" ? detail : "Request failed");
  }
  return res.json() as Promise<T>;
}

export const INSTRUMENTS = ["NIFTY", "BANKNIFTY", "SENSEX"] as const;
export const SCENARIOS = [
  { id: "bullish_trend", label: "Bullish" },
  { id: "bearish_trend", label: "Bearish" },
  { id: "sideways", label: "Sideways" },
] as const;

export const setup1Api = {
  overview: (instrument = "NIFTY", mode = "live", scenario = "bullish_trend") =>
    request<Record<string, unknown>>(
      `/api/v1/setup1/overview?instrument=${instrument}&mode=${mode}&scenario=${scenario}`
    ),
  evaluate: (instrument = "NIFTY", mode = "live", scenario = "bullish_trend") =>
    request<Record<string, unknown>>(
      `/api/v1/setup1/evaluate?instrument=${instrument}&mode=${mode}&scenario=${scenario}`,
      { method: "POST" }
    ),
  calls: () => request<Record<string, unknown>[]>("/api/v1/setup1/calls"),
  activeCalls: () => request<Record<string, unknown>[]>("/api/v1/setup1/calls/active"),
  completedCalls: () => request<Record<string, unknown>[]>("/api/v1/setup1/calls/completed"),
  liveQuote: (instrument = "NIFTY") =>
    request<Record<string, unknown>>(`/api/v1/setup1/live-quote?instrument=${instrument}`),
  call: (id: string) => request<Record<string, unknown>>(`/api/v1/setup1/calls/${id}`),
  monitor: (id: string, premium: string) =>
    request<Record<string, unknown>>(`/api/v1/setup1/calls/${id}/monitor`, {
      method: "POST",
      body: JSON.stringify({ premium, source: "live" }),
    }),
  exit: (id: string, premium: string, reason = "Manual paper exit") =>
    request<Record<string, unknown>>(`/api/v1/setup1/calls/${id}/exit`, {
      method: "POST",
      body: JSON.stringify({ premium, reason }),
    }),
  noTrades: () => request<Record<string, unknown>[]>("/api/v1/setup1/no-trades"),
  alerts: () => request<Record<string, unknown>[]>("/api/v1/setup1/alerts"),
  strategy: () => request<Record<string, unknown>>("/api/v1/setup1/strategy"),
  dataHealth: () => request<Record<string, unknown>>("/api/v1/setup1/data-health"),
  backtestReport: () => request<Record<string, unknown>>("/api/v1/setup1/backtest/fixture-report"),
  marketPacks: () => request<{ packs: Record<string, unknown>[] }>("/api/v1/market-pack"),
  updateMarketPack: (instrument: string, body: Record<string, unknown>) =>
    request<{ ok: boolean; pack: Record<string, unknown> }>(`/api/v1/market-pack/${instrument}`, {
      method: "PATCH",
      body: JSON.stringify(body),
    }),
};
