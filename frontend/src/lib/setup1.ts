const API_BASE = process.env.NEXT_PUBLIC_API_BASE_URL || "http://localhost:8847";

async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, {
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

export const setup1Api = {
  overview: (instrument = "NIFTY", mode = "fixture", scenario = "bullish_trend") =>
    request<Record<string, unknown>>(
      `/api/v1/setup1/overview?instrument=${instrument}&mode=${mode}&scenario=${scenario}`
    ),
  evaluate: (instrument = "NIFTY", mode = "fixture", scenario = "bullish_trend") =>
    request<Record<string, unknown>>(
      `/api/v1/setup1/evaluate?instrument=${instrument}&mode=${mode}&scenario=${scenario}`,
      { method: "POST" }
    ),
  calls: () => request<Record<string, unknown>[]>("/api/v1/setup1/calls"),
  call: (id: string) => request<Record<string, unknown>>(`/api/v1/setup1/calls/${id}`),
  noTrades: () => request<Record<string, unknown>[]>("/api/v1/setup1/no-trades"),
  strategy: () => request<Record<string, unknown>>("/api/v1/setup1/strategy"),
  dataHealth: () => request<Record<string, unknown>>("/api/v1/setup1/data-health"),
};
