"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { RequireAuth } from "@/components/RequireAuth";
import { INSTRUMENTS, SCENARIOS, setup1Api } from "@/lib/setup1";

function DashboardHome() {
  const [instrument, setInstrument] = useState("NIFTY");
  const [scenario, setScenario] = useState("bullish_trend");
  const [data, setData] = useState<Record<string, unknown> | null>(null);
  const [calls, setCalls] = useState<Record<string, unknown>[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [evalResult, setEvalResult] = useState<Record<string, unknown> | null>(null);

  async function load() {
    setError(null);
    try {
      const [ov, cl] = await Promise.all([
        setup1Api.overview(instrument, "live", scenario),
        setup1Api.calls(),
      ]);
      setData(ov);
      setCalls(cl.slice(0, 5));
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to load overview");
    }
  }

  useEffect(() => {
    load();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [instrument, scenario]);

  async function onGenerate() {
    setBusy(true);
    setError(null);
    try {
      const res = await setup1Api.evaluate(instrument, "live", scenario);
      setEvalResult(res);
      await load();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Call generation failed");
    } finally {
      setBusy(false);
    }
  }

  const quote = (data?.quote || {}) as Record<string, unknown>;
  const oi = (data?.oi || {}) as Record<string, unknown>;
  const vix = (data?.vix || {}) as Record<string, unknown>;
  const liveSpot = quote.last_price != null ? String(quote.last_price) : "—";
  const liveIst = quote.exchange_ts_ist ? String(quote.exchange_ts_ist) : "—";

  return (
    <div className="max-w-6xl space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h2 className="text-2xl font-semibold">Generate Setup 1 calls</h2>
          <p className="mt-1 text-sm text-mute">
            Live paper mode · OI + India VIX from market pack · optional TradingView price · paper trading only
          </p>
        </div>
        <button
          type="button"
          onClick={onGenerate}
          disabled={busy}
          className="rounded-md bg-accent px-5 py-2.5 text-sm font-semibold text-canvas disabled:opacity-60"
        >
          {busy ? "Generating…" : "Generate call"}
        </button>
      </div>

      <div className="flex flex-wrap gap-2">
        {INSTRUMENTS.map((sym) => (
          <button
            key={sym}
            type="button"
            onClick={() => setInstrument(sym)}
            className={`rounded-md px-3 py-2 text-sm ${
              instrument === sym ? "bg-accent text-canvas font-semibold" : "border border-line bg-panel"
            }`}
          >
            {sym}
          </button>
        ))}
        <span className="mx-1 self-center text-mute">·</span>
        {SCENARIOS.map((s) => (
          <button
            key={s.id}
            type="button"
            onClick={() => setScenario(s.id)}
            className={`rounded-md px-3 py-2 text-sm ${
              scenario === s.id ? "border border-accent text-accent" : "border border-line bg-panel text-mute"
            }`}
          >
            {s.label}
          </button>
        ))}
      </div>

      {error && (
        <div className="rounded-md border border-danger/40 bg-danger/10 px-3 py-2 text-sm text-danger">{error}</div>
      )}

      {!data ? (
        <div className="text-mute">Loading regime overview…</div>
      ) : (
        <>
          <div className="rounded-lg border border-line bg-elevated/80 px-4 py-3 text-sm text-mute">
            Data source: <span className="font-semibold text-ink">{String(data.data_source)}</span>
            {" · "}spot <span className="font-semibold text-ink">{liveSpot}</span>
            {" · "}{liveIst}
            {" — "}index/VIX from live quotes when available; OI still from paper pack.
            {" "}
            <Link href="/dashboard/oi-vix" className="text-accent underline">
              Edit OI / VIX
            </Link>
            {" · "}
            <Link href="/dashboard/tradingview" className="text-accent underline">
              TradingView price
            </Link>
          </div>

          <div className="grid gap-4 md:grid-cols-3">
            {[
              { label: "Regime", value: String(data.regime) },
              { label: "Overall trend", value: String(data.overall_trend) },
              { label: "Intraday trend", value: String(data.intraday_trend) },
              { label: "Global sentiment", value: String(data.global_sentiment) },
              { label: "OI PCR", value: oi.available ? String(oi.pcr ?? "n/a") : "UNAVAILABLE" },
              { label: "India VIX", value: vix.available ? String(vix.value) : "UNAVAILABLE" },
            ].map((c) => (
              <div key={c.label} className="rounded-lg border border-line bg-panel/80 p-4">
                <p className="text-xs uppercase tracking-[0.16em] text-mute">{c.label}</p>
                <p className="mt-2 text-lg font-semibold capitalize">{c.value.replaceAll("_", " ")}</p>
              </div>
            ))}
          </div>

          <div className="rounded-lg border border-line bg-panel/80 p-4">
            <p className="text-xs uppercase tracking-[0.16em] text-mute">Eligible strategy</p>
            <p className="mt-2 text-sm">
              {(data.eligible_strategies as string[])?.length
                ? (data.eligible_strategies as string[]).join(", ")
                : "NO TRADE — no eligible strategy"}
            </p>
            <p className="mt-2 text-sm text-mute">{String(data.explanation)}</p>
            <p className="mt-2 text-sm">
              Last price: {quote.last_price != null ? String(quote.last_price) : "DATA UNAVAILABLE"} · exchange_ts:{" "}
              {quote.exchange_ts ? String(quote.exchange_ts) : "n/a"}
            </p>
          </div>

          {evalResult && (
            <div
              className={`rounded-lg border p-4 ${
                evalResult.decision === "CALL"
                  ? "border-ok/40 bg-ok/5"
                  : "border-warn/40 bg-warn/5"
              }`}
            >
              <p className="text-sm font-semibold">
                Last evaluation: {String(evalResult.decision)}
                {(evalResult.call as Record<string, unknown> | undefined)?.call_id
                  ? ` · ${String((evalResult.call as Record<string, unknown>).call_id)}`
                  : ""}
              </p>
              {evalResult.decision === "NO_TRADE" && (
                <p className="mt-2 text-sm text-warn">
                  {String((evalResult.audit as Record<string, unknown>)?.reason || "")}
                </p>
              )}
              {evalResult.decision === "CALL" && (
                <div className="mt-2 space-y-1 text-sm">
                  {(() => {
                    const call = (evalResult.call || {}) as Record<string, unknown>;
                    return (
                      <>
                        <p className="text-ok">
                          {String(call.call_id || evalResult.call_id || "")} ·{" "}
                          {String(call.side || "").replaceAll("_", " ").toUpperCase()} ·{" "}
                          {call.option_type ? `${call.option_type} ${call.strike}` : "structure"} · entry{" "}
                          {String(call.entry_price)}
                        </p>
                        <p className="text-mute">{String(call.reason_summary || "")}</p>
                      </>
                    );
                  })()}
                  <Link href="/dashboard/calls" className="text-accent underline">
                    Open Live Calls
                  </Link>
                </div>
              )}
            </div>
          )}

          <div>
            <div className="mb-2 flex items-center justify-between">
              <h3 className="font-semibold">Recent calls</h3>
              <Link href="/dashboard/calls" className="text-sm text-accent underline">
                View all
              </Link>
            </div>
            {!calls.length ? (
              <p className="text-sm text-mute">No calls yet — press Generate call.</p>
            ) : (
              <div className="grid gap-3">
                {calls.map((c) => (
                  <div key={String(c.call_id)} className="rounded-lg border border-line bg-panel/80 p-3 text-sm">
                    <p className="font-medium">
                      {String(c.instrument)} · {String(c.side).replaceAll("_", " ").toUpperCase()} ·{" "}
                      {c.option_type ? `${c.option_type} ${c.strike}` : "multi-leg"}
                    </p>
                    <p className="mt-1 text-mute">{String(c.reason_summary)}</p>
                  </div>
                ))}
              </div>
            )}
          </div>
        </>
      )}
    </div>
  );
}

export default function DashboardPage() {
  return (
    <RequireAuth>
      <DashboardHome />
    </RequireAuth>
  );
}
