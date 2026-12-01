"use client";

import { FormEvent, useEffect, useState } from "react";
import { RequireAuth } from "@/components/RequireAuth";
import { InstrumentTabs, PaperBanner, StatCard } from "@/components/StatCard";
import { INSTRUMENTS, setup1Api } from "@/lib/setup1";

function View() {
  const [instrument, setInstrument] = useState("NIFTY");
  const [pack, setPack] = useState<Record<string, unknown> | null>(null);
  const [overview, setOverview] = useState<Record<string, unknown> | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [ok, setOk] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function load(sym = instrument) {
    setError(null);
    const [packs, ov] = await Promise.all([setup1Api.marketPacks(), setup1Api.overview(sym)]);
    const found = (packs.packs || []).find((p) => String(p.instrument) === sym) || null;
    setPack(found);
    setOverview(ov);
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
      setOk("Saved. Overview and call generation will use these OI/VIX values.");
      setOverview(await setup1Api.overview(instrument));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Save failed (admin role required)");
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

  const oi = (overview?.oi || {}) as Record<string, unknown>;
  const vix = (overview?.vix || {}) as Record<string, unknown>;

  return (
    <div className="max-w-5xl space-y-6">
      <div>
        <h2 className="text-2xl font-semibold">OI & India VIX</h2>
        <p className="mt-1 text-sm text-mute">
          Open interest confirmation and India VIX filter for Setup 1. Editable paper pack until a broker feed is connected.
        </p>
      </div>

      <InstrumentTabs value={instrument} onChange={setInstrument} options={[...INSTRUMENTS]} />
      <PaperBanner text="Paper pack values — labeled clearly, not exchange-licensed live chain data." />

      {error && <p className="text-sm text-danger">{error}</p>}
      {ok && <p className="text-sm text-ok">{ok}</p>}

      {overview && (
        <div className="grid gap-4 md:grid-cols-4">
          <StatCard label="Call OI" value={Number(oi.call_oi || 0).toLocaleString()} />
          <StatCard label="Put OI" value={Number(oi.put_oi || 0).toLocaleString()} />
          <StatCard label="PCR" value={String(oi.pcr ?? "—")} hint={oi.available ? "Available" : "Unavailable"} />
          <StatCard
            label="India VIX"
            value={String(vix.value ?? "—")}
            hint={`${vix.pct_change ?? 0}% · ${String(vix.regime || "")}`}
          />
        </div>
      )}

      {pack && (
        <form onSubmit={onSave} className="grid gap-3 rounded-lg border border-line bg-panel/80 p-4 md:grid-cols-2">
          <p className="md:col-span-2 text-sm font-medium">Edit paper pack (admin)</p>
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
            Paper option chain available
          </label>
          <div className="md:col-span-2">
            <button
              type="submit"
              disabled={busy}
              className="rounded-md bg-accent px-4 py-2 text-sm font-semibold text-canvas disabled:opacity-60"
            >
              {busy ? "Saving…" : "Save market pack"}
            </button>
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
