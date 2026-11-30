"use client";

import { FormEvent, useEffect, useState } from "react";
import { RequireAuth } from "@/components/RequireAuth";
import { INSTRUMENTS, setup1Api } from "@/lib/setup1";

function View() {
  const [instrument, setInstrument] = useState("NIFTY");
  const [pack, setPack] = useState<Record<string, unknown> | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [ok, setOk] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function load(sym = instrument) {
    setError(null);
    const data = await setup1Api.marketPacks();
    const found = (data.packs || []).find((p) => String(p.instrument) === sym) || null;
    setPack(found);
  }

  useEffect(() => {
    load().catch((e) => setError(e instanceof Error ? e.message : "Load failed"));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [instrument]);

  async function onSave(e: FormEvent) {
    e.preventDefault();
    if (!pack) return;
    setBusy(true);
    setError(null);
    setOk(null);
    try {
      const res = await setup1Api.updateMarketPack(instrument, {
        last_price: Number(pack.last_price),
        call_oi: Number(pack.call_oi),
        put_oi: Number(pack.put_oi),
        vix: Number(pack.vix),
        vix_pct_change: Number(pack.vix_pct_change),
        vix_regime: String(pack.vix_regime || "normal"),
        option_chain_available: Boolean(pack.option_chain_available),
        scenario: String(pack.scenario || "bullish_trend"),
      });
      setPack(res.pack);
      setOk("Market pack saved — Generate call on Overview will use these OI/VIX values.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Save failed");
    } finally {
      setBusy(false);
    }
  }

  function field(key: string, label: string, step = "1") {
    return (
      <label className="text-sm">
        <span className="text-mute">{label}</span>
        <input
          type="number"
          step={step}
          className="mt-1 w-full rounded-md border border-line bg-elevated px-3 py-2"
          value={pack?.[key] != null ? String(pack[key]) : ""}
          onChange={(e) => setPack((p) => ({ ...(p || {}), [key]: e.target.value }))}
          required
        />
      </label>
    );
  }

  return (
    <div className="max-w-3xl space-y-4">
      <div>
        <h2 className="text-2xl font-semibold">OI & India VIX</h2>
        <p className="mt-1 text-sm text-mute">
          Paper market pack used by Setup 1 until a licensed broker feed is connected. Edit values, then generate
          calls from Overview.
        </p>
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
      </div>

      {error && <p className="text-sm text-danger">{error}</p>}
      {ok && <p className="text-sm text-ok">{ok}</p>}

      {pack && (
        <form onSubmit={onSave} className="grid gap-3 rounded-lg border border-line bg-panel/80 p-4 md:grid-cols-2">
          {field("last_price", "Last price", "0.05")}
          {field("call_oi", "Call OI", "1000")}
          {field("put_oi", "Put OI", "1000")}
          {field("vix", "India VIX", "0.1")}
          {field("vix_pct_change", "VIX % change", "0.1")}
          <label className="text-sm">
            <span className="text-mute">Scenario bias</span>
            <select
              className="mt-1 w-full rounded-md border border-line bg-elevated px-3 py-2"
              value={String(pack.scenario || "bullish_trend")}
              onChange={(e) => setPack((p) => ({ ...(p || {}), scenario: e.target.value }))}
            >
              <option value="bullish_trend">Bullish</option>
              <option value="bearish_trend">Bearish</option>
              <option value="sideways">Sideways</option>
            </select>
          </label>
          <label className="flex items-center gap-2 text-sm md:col-span-2">
            <input
              type="checkbox"
              checked={Boolean(pack.option_chain_available)}
              onChange={(e) => setPack((p) => ({ ...(p || {}), option_chain_available: e.target.checked }))}
            />
            Paper option chain available (required for CE/PE call generation)
          </label>
          <div className="md:col-span-2">
            <button
              type="submit"
              disabled={busy}
              className="rounded-md bg-accent px-4 py-2 text-sm font-semibold text-canvas disabled:opacity-60"
            >
              {busy ? "Saving…" : "Save market pack"}
            </button>
            {pack.pcr != null && (
              <span className="ml-3 text-sm text-mute">PCR {String(pack.pcr)}</span>
            )}
          </div>
        </form>
      )}
    </div>
  );
}

export default function Page() {
  return (
    <RequireAuth>
      <View />
    </RequireAuth>
  );
}
