/** Browser API base. Empty = same origin (required for the published app). */
export function apiBase(): string {
  const raw = process.env.NEXT_PUBLIC_API_BASE_URL;
  if (raw == null || raw === "" || raw === "/") return "";
  return raw.replace(/\/$/, "");
}
