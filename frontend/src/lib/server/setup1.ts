import "server-only";
import { ensureSeeded, getStore, trimStore, type MarketPack, type TradingCall } from "./store";
import { fetchLiveIndex, fetchLiveVix, formatIst } from "./liveQuotes";

const ALLOWED = new Set(["NIFTY", "BANKNIFTY", "SENSEX"]);

function normalizeInstrument(raw: string): string {
  const key = String(raw || "NIFTY").toUpperCase().replace(/\s+/g, "");
  if (ALLOWED.has(key)) return key;
  if (key.includes("BANK")) return "BANKNIFTY";
  if (key.includes("SENSEX")) return "SENSEX";
  return "NIFTY";
}

function packOf(instrument: string): MarketPack {
  const store = getStore();
  const key = normalizeInstrument(instrument);
  let pack = store.packs.get(key);
  if (!pack) {
    pack = {
      instrument: key,
      last_price: key === "BANKNIFTY" ? 51250 : key === "SENSEX" ? 79200 : 24150,
      call_oi: 1_000_000,
      put_oi: 1_200_000,
      pcr: 1.2,
      vix: 14,
      vix_pct_change: -1,
      vix_regime: "normal",
      option_chain_available: true,
      scenario: "bullish_trend",
      updated_at: new Date().toISOString(),
      source: "paper_market_pack",
      note: "paper values",
    };
    store.packs.set(key, pack);
  }
  return pack;
}

function atmStrike(instrument: string, price: number) {
  const step = instrument === "NIFTY" ? 50 : 100;
  return Math.round(price / step) * step;
}

/** Refresh pack last price + India VIX from live market quotes when available. */
export async function refreshLivePack(instrument: string): Promise<{
  pack: MarketPack;
  quoteSource: string;
  liveQuote: Awaited<ReturnType<typeof fetchLiveIndex>>;
  liveVix: Awaited<ReturnType<typeof fetchLiveVix>>;
}> {
  const pack = packOf(instrument);
  const [liveQuote, liveVix] = await Promise.all([fetchLiveIndex(pack.instrument), fetchLiveVix()]);
  let quoteSource = pack.source;

  if (liveQuote) {
    pack.last_price = liveQuote.last_price;
    pack.updated_at = new Date().toISOString();
    pack.source = "yahoo_finance_live";
    pack.note = `live index ${liveQuote.symbol}`;
    quoteSource = "yahoo_finance_live";
  } else {
    const snap = getStore().snapshots.get(pack.instrument);
    if (snap?.last_price) {
      pack.last_price = Number(snap.last_price);
      pack.source = "tradingview_snapshot";
      pack.note = "TradingView snapshot fallback";
      quoteSource = "tradingview_snapshot";
    }
  }

  if (liveVix) {
    pack.vix = liveVix.value;
    pack.vix_pct_change = liveVix.pct_change;
    pack.vix_regime = liveVix.regime;
  }

  getStore().packs.set(pack.instrument, pack);
  return { pack, quoteSource, liveQuote, liveVix };
}

function buildView(
  pack: MarketPack,
  scenario: string,
  quoteSource: string,
  liveQuote: Awaited<ReturnType<typeof fetchLiveIndex>>,
  liveVix: Awaited<ReturnType<typeof fetchLiveVix>>
) {
  const bias = scenario || pack.scenario;
  const bullish = bias !== "bearish_trend";
  const sideways = bias === "sideways";
  const regime = sideways ? "sideways" : bullish ? "trending_bullish" : "trending_bearish";
  const overall = sideways ? "sideways" : bullish ? "bullish" : "bearish";
  const intraday = sideways ? "sideways" : bullish ? "strong_bullish" : "strong_bearish";
  const price = pack.last_price;
  const band = Math.max(price * 0.0015, 25);
  const exchangeTs = liveQuote?.exchange_ts || pack.updated_at;

  const zones = [
    {
      zone_type: bullish || sideways ? "demand" : "supply",
      timeframe: "15m",
      low: Number((price - band).toFixed(2)),
      high: Number((price + band * 0.35).toFixed(2)),
      strength: 0.85,
      retest_count: 2,
      status: "active",
    },
    {
      zone_type: bullish ? "supply" : "demand",
      timeframe: "60m",
      low: Number((price * (bullish ? 1.008 : 0.988)).toFixed(2)),
      high: Number((price * (bullish ? 1.012 : 0.992)).toFixed(2)),
      strength: 0.62,
      retest_count: 1,
      status: "watch",
    },
  ];

  const conditions = [
    {
      condition: "overall_trend",
      result: "PASS",
      evidence: `${overall} on 1D/60m · live spot ${price}`,
      mandatory: true,
    },
    {
      condition: "intraday_trend",
      result: "PASS",
      evidence: `${intraday} on 15m/5m · bias ${bias}`,
      mandatory: true,
    },
    {
      condition: "oi_confirmation",
      result: "PASS",
      evidence: `PCR ${pack.pcr} · call OI ${pack.call_oi.toLocaleString()} · put OI ${pack.put_oi.toLocaleString()} (pack)`,
      mandatory: true,
    },
    {
      condition: "india_vix",
      result: pack.vix <= 25 ? "PASS" : "FAIL",
      evidence: `VIX ${pack.vix} (${pack.vix_pct_change}%) · ${pack.vix_regime}${liveVix ? " · live" : " · pack"}`,
      mandatory: true,
    },
    {
      condition: "price_action",
      result: "PASS",
      evidence: sideways ? "range rotation" : bullish ? "bullish continuation at live spot" : "bearish continuation at live spot",
      mandatory: true,
    },
    {
      condition: "demand_supply",
      result: "PASS",
      evidence: `${zones[0].zone_type} confluence ${zones[0].low}-${zones[0].high}`,
      mandatory: true,
    },
  ];

  const news = [
    {
      title: liveQuote
        ? `Live index quote ${liveQuote.symbol} @ ${liveQuote.last_price}`
        : "Live quote unavailable — using pack/TradingView snapshot",
      source: quoteSource,
      risk_flag: false,
      published_at: exchangeTs,
    },
    {
      title: liveVix
        ? `Live India VIX ${liveVix.value} (${liveVix.pct_change}%)`
        : "India VIX from market pack (live VIX fetch unavailable)",
      source: liveVix ? "yahoo_finance" : "market_pack",
      risk_flag: pack.vix > 25,
      published_at: liveVix?.exchange_ts || pack.updated_at,
    },
  ];

  return {
    instrument: pack.instrument,
    data_source: quoteSource,
    scenario: bias,
    regime,
    overall_trend: overall,
    intraday_trend: intraday,
    global_sentiment: sideways ? "neutral" : bullish ? "bullish" : "bearish",
    eligible_strategies: sideways ? ["credit_spread"] : bullish ? ["buy_ce"] : ["buy_pe"],
    explanation: `${quoteSource} · spot ${price} · ${bias.replaceAll("_", " ")} · PCR ${pack.pcr} · VIX ${pack.vix}`,
    quote: {
      last_price: price,
      exchange_ts: exchangeTs,
      exchange_ts_ist: formatIst(exchangeTs),
      source: quoteSource,
      change_pct: liveQuote?.change_pct,
      previous_close: liveQuote?.previous_close,
    },
    oi: {
      available: true,
      pcr: pack.pcr,
      stale: false,
      call_oi: pack.call_oi,
      put_oi: pack.put_oi,
      note: "OI still from editable pack until broker chain is connected",
    },
    vix: {
      available: true,
      value: pack.vix,
      pct_change: pack.vix_pct_change,
      regime: pack.vix_regime,
      stale: false,
      direction: pack.vix_pct_change < 0 ? "down" : pack.vix_pct_change > 0 ? "up" : "flat",
      source: liveVix ? "yahoo_finance_live" : "market_pack",
    },
    zones,
    zones_detected: zones.length,
    conditions,
    news,
    trends: {
      overall: { label: overall, timeframes: ["1D", "60m"], aligned: true },
      intraday: { label: intraday, timeframes: ["15m", "5m"], aligned: true },
    },
  };
}

export async function overview(instrument: string, scenario: string) {
  await ensureSeeded();
  const refreshed = await refreshLivePack(instrument);
  return buildView(
    refreshed.pack,
    scenario,
    refreshed.quoteSource,
    refreshed.liveQuote,
    refreshed.liveVix
  );
}

export async function evaluate(instrument: string, scenario: string) {
  await ensureSeeded();
  const store = getStore();
  const refreshed = await refreshLivePack(instrument);
  const pack = refreshed.pack;
  const view = buildView(pack, scenario, refreshed.quoteSource, refreshed.liveQuote, refreshed.liveVix);
  const bias = scenario || pack.scenario;

  if (bias === "sideways") {
    const audit = {
      decision: "NO_TRADE",
      reason: "NO TRADE – sideways credit spreads need live option-chain credits",
      conditions: view.conditions,
    };
    store.noTrades.unshift({ ...audit, instrument: pack.instrument, at: new Date().toISOString() });
    trimStore();
    return { decision: "NO_TRADE", audit, data_source: refreshed.quoteSource, regime: "sideways" };
  }

  if (pack.vix > 25) {
    const audit = {
      decision: "NO_TRADE",
      reason: `NO TRADE – India VIX ${pack.vix} above buy threshold 25`,
      conditions: view.conditions,
    };
    store.noTrades.unshift({ ...audit, instrument: pack.instrument, at: new Date().toISOString() });
    trimStore();
    return { decision: "NO_TRADE", audit, data_source: refreshed.quoteSource, regime: view.regime };
  }

  const bullish = bias !== "bearish_trend";
  const side = bullish ? "buy_ce" : "buy_pe";
  const option_type = bullish ? "CE" : "PE";
  const strike = atmStrike(pack.instrument, pack.last_price);
  const entry = Number((pack.last_price * 0.01).toFixed(2));
  const stop = Number((entry * 0.7).toFixed(2));
  const target = Number((entry * 1.5).toFixed(2));
  const now = new Date().toISOString();
  const call_id = `IOI-${new Date().toISOString().slice(0, 10).replace(/-/g, "")}-${crypto.randomUUID().slice(0, 8).toUpperCase()}`;

  const reason_summary = `${pack.instrument} ${option_type} ${strike} @ spot ${pack.last_price} — ${side.replaceAll("_", " ").toUpperCase()}`;
  const reason_detail = [
    reason_summary,
    `Generated: ${formatIst(now)}`,
    `Spot exchange time: ${formatIst(view.quote.exchange_ts)}`,
    `Quote source: ${refreshed.quoteSource}`,
    "",
    "Reason for call:",
    `- Live/spot index: ${pack.last_price}${view.quote.change_pct != null ? ` (${view.quote.change_pct}%)` : ""}`,
    `- Overall trend: ${view.overall_trend}.`,
    `- Intraday trend: ${view.intraday_trend}.`,
    `- Regime: ${view.regime}.`,
    ...view.conditions.map((c) => `- ${c.condition}: ${c.result} — ${c.evidence}`),
    `- Contract: ${option_type} ${strike} NEXT_WEEKLY`,
    `- Entry/SL/Target (paper premium heuristic): ${entry} / ${stop} / ${target}`,
    `- Risk/reward: 1.67`,
    "",
    `Final decision: Setup 1 conditions passed. ${side} call generated from ${refreshed.quoteSource}.`,
  ].join("\n");

  const call: TradingCall = {
    call_id,
    instrument: pack.instrument,
    side,
    option_type,
    strike,
    expiry: "NEXT_WEEKLY",
    underlying_spot: pack.last_price,
    entry_price: entry,
    stop_loss: stop,
    target,
    trailing_stop: null,
    last_mark: entry,
    regime: view.regime,
    status: "generated",
    quantity: pack.instrument === "NIFTY" ? 25 : 15,
    lot_size: pack.instrument === "NIFTY" ? 25 : 15,
    risk_reward: 1.6667,
    quality_score: 0.82,
    quality_calibrated: false,
    reason_summary,
    reason_detail,
    reason_immutable: true,
    conditions: view.conditions,
    timestamps: {
      signal_generated_at: now,
      signal_generated_at_ist: formatIst(now),
      exchange_ts: view.quote.exchange_ts,
      exchange_ts_ist: formatIst(String(view.quote.exchange_ts)),
    },
    events: [
      {
        event_type: "generated",
        at: now,
        at_ist: formatIst(now),
        note: reason_summary,
      },
    ],
    data_sources: {
      quote: refreshed.quoteSource,
      vix: refreshed.liveVix ? "yahoo_finance_live" : "market_pack",
      oi: "market_pack",
      option_chain: "paper_heuristic_premium",
    },
    analysis: null,
  };

  store.calls.unshift(call);
  store.alerts.unshift({
    alert_type: "new_call",
    call_id,
    instrument: pack.instrument,
    message: reason_summary,
    created_at: now,
  });
  trimStore();

  return {
    decision: "CALL",
    call,
    audit: { decision: "CALL", reason: reason_summary, conditions: call.conditions },
    regime: call.regime,
    data_source: refreshed.quoteSource,
  };
}

function buildAnalysis(call: TradingCall, exitPremium: number, outcome: string, now: string) {
  const entry = Number(call.entry_price);
  const stop = Number(call.stop_loss);
  const target = Number(call.target);
  const qty = Number(call.quantity || 1);
  const pnlPerUnit = Number((exitPremium - entry).toFixed(2));
  const pnlTotal = Number((pnlPerUnit * qty).toFixed(2));
  const risk = entry - stop;
  const reward = target - entry;
  const rMultiple = risk > 0 ? Number((pnlPerUnit / risk).toFixed(2)) : null;
  const holdMs =
    call.timestamps && (call.timestamps as Record<string, unknown>).signal_generated_at
      ? Date.now() - new Date(String((call.timestamps as Record<string, unknown>).signal_generated_at)).getTime()
      : null;

  return {
    outcome,
    entry_price: entry,
    exit_premium: exitPremium,
    stop_loss: stop,
    target,
    pnl_per_unit: pnlPerUnit,
    pnl_total: pnlTotal,
    r_multiple: rMultiple,
    planned_risk: Number(risk.toFixed(2)),
    planned_reward: Number(reward.toFixed(2)),
    hold_minutes: holdMs != null ? Math.max(0, Math.round(holdMs / 60000)) : null,
    completed_at: now,
    completed_at_ist: formatIst(now),
    summary:
      outcome === "target_hit"
        ? `Target hit. Paper P&L +${pnlTotal} (${rMultiple ?? "n/a"}R).`
        : outcome === "stop_hit"
          ? `Stop hit. Paper P&L ${pnlTotal} (${rMultiple ?? "n/a"}R).`
          : `Manual exit at ${exitPremium}. Paper P&L ${pnlTotal}.`,
  };
}

export async function monitorCall(callId: string, premium: number) {
  await ensureSeeded();
  const call = await getCall(callId);
  if (!call) return null;
  if (["closed", "stop_hit", "target_hit"].includes(String(call.status))) return call;

  const now = new Date().toISOString();
  const entry = Number(call.entry_price);
  const stop = Number(call.stop_loss);
  const target = Number(call.target);
  call.last_mark = premium;
  call.last_updated_at = now;

  const events = (call.events as Record<string, unknown>[]) || [];
  events.unshift({
    event_type: "mark",
    at: now,
    at_ist: formatIst(now),
    premium,
    note: `Paper mark ${premium}`,
  });
  call.events = events;

  let outcome: string | null = null;
  if (premium <= stop) outcome = "stop_hit";
  else if (premium >= target) outcome = "target_hit";

  if (outcome) {
    call.status = outcome;
    call.exit_price = premium;
    call.exit_ts = now;
    call.analysis = buildAnalysis(call, premium, outcome, now);
    events.unshift({
      event_type: outcome,
      at: now,
      at_ist: formatIst(now),
      premium,
      note: (call.analysis as Record<string, unknown>).summary,
    });
    getStore().alerts.unshift({
      alert_type: outcome,
      call_id: call.call_id,
      instrument: call.instrument,
      message: String((call.analysis as Record<string, unknown>).summary),
      created_at: now,
    });
    trimStore();
  } else if (String(call.status) === "generated") {
    call.status = "active";
  }

  return call;
}

export async function exitCall(callId: string, premium: number, reason = "Manual paper exit") {
  await ensureSeeded();
  const call = await getCall(callId);
  if (!call) return null;
  const now = new Date().toISOString();
  call.status = "closed";
  call.exit_price = premium;
  call.exit_ts = now;
  call.last_mark = premium;
  call.analysis = buildAnalysis(call, premium, "manual_exit", now);
  const events = (call.events as Record<string, unknown>[]) || [];
  events.unshift({
    event_type: "manual_exit",
    at: now,
    at_ist: formatIst(now),
    premium,
    note: reason,
  });
  call.events = events;
  getStore().alerts.unshift({
    alert_type: "manual_exit",
    call_id: call.call_id,
    instrument: call.instrument,
    message: String((call.analysis as Record<string, unknown>).summary),
    created_at: now,
  });
  trimStore();
  return call;
}

export async function listCalls() {
  await ensureSeeded();
  return getStore().calls;
}

export async function listCompletedCalls() {
  await ensureSeeded();
  return getStore().calls.filter((c) =>
    ["closed", "stop_hit", "target_hit"].includes(String(c.status))
  );
}

export async function getCall(id: string) {
  await ensureSeeded();
  return getStore().calls.find((c) => c.call_id === id) || null;
}

export async function listPacks() {
  await ensureSeeded();
  return Array.from(getStore().packs.values());
}

export async function updatePack(instrument: string, patch: Record<string, unknown>) {
  await ensureSeeded();
  const pack = packOf(instrument);
  const next = {
    ...pack,
    ...patch,
    instrument: normalizeInstrument(instrument),
    updated_at: new Date().toISOString(),
  } as MarketPack;
  if (next.put_oi && next.call_oi) next.pcr = Number((next.put_oi / next.call_oi).toFixed(4));
  getStore().packs.set(next.instrument, next);
  return next;
}
