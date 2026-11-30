"use client";

import { useEffect, useRef } from "react";

const SYMBOLS: Record<string, string> = {
  NIFTY: "NSE:NIFTY",
  BANKNIFTY: "NSE:BANKNIFTY",
  SENSEX: "BSE:SENSEX",
};

export function TradingViewChart({
  instrument = "NIFTY",
  height = 420,
}: {
  instrument?: string;
  height?: number;
}) {
  const containerRef = useRef<HTMLDivElement>(null);
  const symbol = SYMBOLS[instrument.toUpperCase()] || "NSE:NIFTY";

  useEffect(() => {
    const el = containerRef.current;
    if (!el) return;
    el.innerHTML = "";

    const widget = document.createElement("div");
    widget.className = "tradingview-widget-container__widget";
    el.appendChild(widget);

    const script = document.createElement("script");
    script.src = "https://s3.tradingview.com/external-embedding/embed-widget-advanced-chart.js";
    script.type = "text/javascript";
    script.async = true;
    script.innerHTML = JSON.stringify({
      autosize: true,
      symbol,
      interval: "5",
      timezone: "Asia/Kolkata",
      theme: "dark",
      style: "1",
      locale: "en",
      allow_symbol_change: true,
      calendar: false,
      support_host: "https://www.tradingview.com",
      hide_top_toolbar: false,
      hide_legend: false,
    });
    el.appendChild(script);

    return () => {
      el.innerHTML = "";
    };
  }, [symbol]);

  return (
    <div className="overflow-hidden rounded-lg border border-line bg-elevated">
      <div className="flex items-center justify-between border-b border-line px-3 py-2 text-xs text-mute">
        <span>TradingView · {symbol} · temporary visual check</span>
        <a
          className="text-accent hover:underline"
          href={`https://www.tradingview.com/chart/?symbol=${encodeURIComponent(symbol)}`}
          target="_blank"
          rel="noreferrer"
        >
          Open on TradingView
        </a>
      </div>
      <div className="tradingview-widget-container" ref={containerRef} style={{ height }} />
    </div>
  );
}
