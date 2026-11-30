import "server-only";
import { SignJWT, jwtVerify } from "jose";
import { cookies } from "next/headers";
import bcrypt from "bcryptjs";
import { ensureSeeded, getStore, publicUser, type User } from "./store";

const ACCESS = "ioi_access";
const REFRESH = "ioi_refresh";

function secretKey() {
  const raw = process.env.APP_JWT_SECRET || process.env.JWT_SECRET_KEY || "DEV_ONLY_CHANGE_ME_IN_ENV_32CHARS_MIN";
  return new TextEncoder().encode(raw);
}

async function signToken(user: User, minutes: number) {
  return new SignJWT({
    sub: user.id,
    email: user.email,
    role: user.role.name,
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
  const access = await signToken(user, 60 * 12);
  const refresh = await signToken(user, 60 * 24 * 7);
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
  const token = jar.get(ACCESS)?.value || jar.get(REFRESH)?.value;
  if (!token) return null;
  try {
    const { payload } = await jwtVerify(token, secretKey());
    const email = String(payload.email || "");
    return getStore().users.get(email) || null;
  } catch {
    return null;
  }
}

export async function login(email: string, password: string) {
  await ensureSeeded();
  const user = getStore().users.get(email.toLowerCase());
  if (!user || !user.is_active) return null;
  const ok = await bcrypt.compare(password, user.password_hash);
  if (!ok) return null;
  await setAuthCookies(user);
  return publicUser(user);
}

export async function register(email: string, password: string, full_name?: string) {
  await ensureSeeded();
  const store = getStore();
  const key = email.toLowerCase();
  if (store.users.has(key)) throw new Error("Email already registered");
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
