import "server-only";
import { randomBytes } from "node:crypto";
import { SignJWT, jwtVerify } from "jose";
import { cookies } from "next/headers";
import bcrypt from "bcryptjs";
import { ensureSeeded, getStore, publicUser, type User } from "./store";

const ACCESS = "ioi_access";
const REFRESH = "ioi_refresh";

const g = globalThis as unknown as { __ioiJwtSecret?: Uint8Array };

function secretKey(): Uint8Array {
  const fromEnv = (process.env.APP_JWT_SECRET || "").trim();
  if (fromEnv.length >= 32) {
    return new TextEncoder().encode(fromEnv);
  }
  if (!g.__ioiJwtSecret) {
    g.__ioiJwtSecret = randomBytes(48);
  }
  return g.__ioiJwtSecret;
}

async function signToken(user: User, minutes: number, kind: "access" | "refresh") {
  return new SignJWT({
    sub: user.id,
    email: user.email,
    role: user.role.name,
    typ: kind,
  })
    .setProtectedHeader({ alg: "HS256" })
    .setIssuedAt()
    .setExpirationTime(`${minutes}m`)
    .sign(secretKey());
}

function cookieSecure() {
  return process.env.NODE_ENV === "production";
}

export async function setAuthCookies(user: User) {
  const jar = await cookies();
  const access = await signToken(user, 60 * 12, "access");
  const refresh = await signToken(user, 60 * 24 * 7, "refresh");
  jar.set(ACCESS, access, {
    httpOnly: true,
    sameSite: "lax",
    secure: cookieSecure(),
    path: "/",
    maxAge: 60 * 60 * 12,
  });
  jar.set(REFRESH, refresh, {
    httpOnly: true,
    sameSite: "lax",
    secure: cookieSecure(),
    path: "/",
    maxAge: 60 * 60 * 24 * 7,
  });
}

export async function clearAuthCookies() {
  const jar = await cookies();
  jar.set(ACCESS, "", { httpOnly: true, path: "/", maxAge: 0 });
  jar.set(REFRESH, "", { httpOnly: true, path: "/", maxAge: 0 });
}

export async function currentUser(): Promise<User | null> {
  await ensureSeeded();
  const jar = await cookies();
  // Access token only — refresh cookie is not accepted as a session on API routes.
  const token = jar.get(ACCESS)?.value;
  if (!token) return null;
  try {
    const { payload } = await jwtVerify(token, secretKey());
    if (payload.typ && payload.typ !== "access") return null;
    const email = String(payload.email || "");
    const user = getStore().users.get(email) || null;
    if (!user || !user.is_active) return null;
    if (payload.role && payload.role !== user.role.name) return null;
    return user;
  } catch {
    return null;
  }
}

export function isAdmin(user: User): boolean {
  return user.role.name === "admin";
}

const loginAttempts = new Map<string, { count: number; resetAt: number }>();

function rateLimitLogin(key: string): boolean {
  const now = Date.now();
  const row = loginAttempts.get(key);
  if (!row || row.resetAt < now) {
    loginAttempts.set(key, { count: 1, resetAt: now + 15 * 60 * 1000 });
    return true;
  }
  if (row.count >= 20) return false;
  row.count += 1;
  return true;
}

export async function login(email: string, password: string) {
  await ensureSeeded();
  // Key by email only — do not trust client-supplied forwarded IP headers.
  const key = email.toLowerCase();
  if (!rateLimitLogin(key)) return { error: "Too many login attempts. Try again later." as const };
  const user = getStore().users.get(email.toLowerCase());
  if (!user || !user.is_active) return null;
  const ok = await bcrypt.compare(password, user.password_hash);
  if (!ok) return null;
  await setAuthCookies(user);
  return publicUser(user);
}

export async function register(email: string, password: string, full_name?: string) {
  await ensureSeeded();
  if (process.env.APP_ALLOW_REGISTER !== "1") {
    throw new Error("Registration is disabled. Sign in with the configured admin account.");
  }
  const store = getStore();
  const key = email.toLowerCase();
  if (store.users.has(key)) throw new Error("Email already registered");
  if (password.length < 12) throw new Error("Password must be at least 12 characters");
  // Always create non-admin users via register; admin comes only from APP_ADMIN_* secrets.
  const user: User = {
    id: `user-${crypto.randomUUID()}`,
    email: key,
    full_name: full_name || null,
    is_active: true,
    role: { id: "role-user", name: "user" },
    created_at: new Date().toISOString(),
    password_hash: await bcrypt.hash(password, 10),
  };
  store.users.set(key, user);
  await setAuthCookies(user);
  return publicUser(user);
}
