import "server-only";
import bcrypt from "bcryptjs";

export type Role = { id: string; name: string };
export type User = {
  id: string;
  email: string;
  full_name: string | null;
  is_active: boolean;
  role: Role;
  created_at: string;
  password_hash: string;
};

export type MarketPack = {
  instrument: string;
  last_price: number;
  call_oi: number;
  put_oi: number;
  pcr: number;
  vix: number;
  vix_pct_change: number;
  vix_regime: string;
  option_chain_available: boolean;
  scenario: string;
  updated_at: string;
  source: string;
  note: string;
};

export type TradingCall = Record<string, unknown>;

type Store = {
  users: Map<string, User>;
  packs: Map<string, MarketPack>;
  snapshots: Map<string, Record<string, unknown>>;
  calls: TradingCall[];
  noTrades: Record<string, unknown>[];
  alerts: Record<string, unknown>[];
  seeded: boolean;
};

const g = globalThis as unknown as { __ioiStore?: Store };

function emptyStore(): Store {
  return {
    users: new Map(),
    packs: new Map(),
    snapshots: new Map(),
    calls: [],
    noTrades: [],
    alerts: [],
    seeded: false,
  };
}

export function getStore(): Store {
  if (!g.__ioiStore) g.__ioiStore = emptyStore();
  return g.__ioiStore;
}

function defaultPack(instrument: string): MarketPack {
  const defaults: Record<string, Partial<MarketPack>> = {
    NIFTY: { last_price: 24150, call_oi: 1_150_000, put_oi: 1_420_000, pcr: 1.23 },
    BANKNIFTY: { last_price: 51250, call_oi: 980_000, put_oi: 1_110_000, pcr: 1.13 },
    SENSEX: { last_price: 79200, call_oi: 640_000, put_oi: 710_000, pcr: 1.11 },
  };
  const d = defaults[instrument] || defaults.NIFTY;
  return {
    instrument,
    last_price: Number(d.last_price),
    call_oi: Number(d.call_oi),
    put_oi: Number(d.put_oi),
    pcr: Number(d.pcr),
    vix: 13.8,
    vix_pct_change: -1.5,
    vix_regime: "normal",
    option_chain_available: true,
    scenario: "bullish_trend",
    updated_at: new Date().toISOString(),
    source: "paper_market_pack",
    note: "paper values for Setup 1 call generation",
  };
}

export async function ensureSeeded(): Promise<void> {
  const store = getStore();
  if (store.seeded) return;

  const adminHash = await bcrypt.hash("ChangeMeAdmin!234", 10);
  const admin: User = {
    id: "user-admin",
    email: "admin@example.com",
    full_name: "Local Admin",
    is_active: true,
    role: { id: "role-admin", name: "admin" },
    created_at: new Date().toISOString(),
    password_hash: adminHash,
  };
  store.users.set(admin.email, admin);

  for (const sym of ["NIFTY", "BANKNIFTY", "SENSEX"]) {
    store.packs.set(sym, defaultPack(sym));
  }
  store.seeded = true;
}

export function publicUser(u: User): Omit<User, "password_hash"> {
  const { password_hash: _, ...rest } = u;
  return rest;
}
