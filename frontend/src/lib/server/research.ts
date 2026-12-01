/** Phase 3 CPR / previous-session helpers for same-origin API (no secrets). */

export type CprLevels = {
  pivot: number;
  bc: number;
  tc: number;
  r1: number;
  r2: number;
  r3: number;
  s1: number;
  s2: number;
  s3: number;
  width: number;
  width_pct: number;
};

export function computeCpr(prevHigh: number, prevLow: number, prevClose: number): CprLevels {
  const pivot = (prevHigh + prevLow + prevClose) / 3;
  const bcRaw = (prevHigh + prevLow) / 2;
  const tcRaw = pivot - bcRaw + pivot;
  const tc = Math.max(tcRaw, bcRaw);
  const bc = Math.min(tcRaw, bcRaw);
  const width = Math.abs(tc - bc);
  const mid = (prevHigh + prevLow) / 2 || 1;
  return {
    pivot,
    bc,
    tc,
    r1: 2 * pivot - prevLow,
    s1: 2 * pivot - prevHigh,
    r2: pivot + (prevHigh - prevLow),
    s2: pivot - (prevHigh - prevLow),
    r3: prevHigh + 2 * (pivot - prevLow),
    s3: prevLow - 2 * (prevHigh - pivot),
    width,
    width_pct: (width / mid) * 100,
  };
}

export function kiteStatusFromEnv() {
  const apiKey = Boolean((process.env.APP_KITE_API_KEY || process.env.KITE_API_KEY || "").trim());
  const apiSecret = Boolean((process.env.APP_KITE_API_SECRET || process.env.KITE_API_SECRET || "").trim());
  const accessToken = Boolean((process.env.APP_KITE_ACCESS_TOKEN || process.env.KITE_ACCESS_TOKEN || "").trim());
  const marketDataReady = apiKey && accessToken;
  return {
    path: "A",
    provider: "zerodha_kite_connect",
    credentials: {
      api_key_present: apiKey,
      api_secret_present: apiSecret,
      access_token_present: accessToken,
      market_data_ready: marketDataReady,
      login_exchange_ready: apiKey && apiSecret,
      note: marketDataReady
        ? "Credentials present in host env; live probe runs on FastAPI backend."
        : "Add APP_KITE_* secrets to enable Path A. Falling back to paper/Yahoo.",
    },
    configured: marketDataReady,
    limitations: [
      "Expired option contracts have no historical candles on Kite.",
      "Continuous historical mode is day candles for futures only.",
      "Instrument tokens for expired contracts must be archived while live.",
      "Access token expires every trading morning.",
      "Public redistribution of raw Kite market data may violate exchange terms.",
    ],
    underlyings: ["NIFTY", "BANKNIFTY", "SENSEX"],
    orders_enabled: false,
    paper_only: true,
    live_probe: {
      ok: false,
      reason: marketDataReady ? "use_backend_kite_status_for_live_probe" : "credentials_missing",
    },
    fallback: "fixture/live paper pack when Kite not configured",
  };
}
