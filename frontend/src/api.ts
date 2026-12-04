const TOKEN_KEY = "bf_token";
export const getToken = () => localStorage.getItem(TOKEN_KEY);
export const setToken = (t: string | null) => (t ? localStorage.setItem(TOKEN_KEY, t) : localStorage.removeItem(TOKEN_KEY));

export class ApiError extends Error {
  constructor(public status: number, message: string) { super(message); }
}

function detailToText(d: unknown): string {
  if (typeof d === "string") return d;
  if (Array.isArray(d)) return d.map((e: any) => `${(e.loc ?? []).slice(1).join(".")} : ${e.msg}`).join(" ; ");
  return "Erreur inattendue";
}

async function raw(path: string, init: RequestInit = {}): Promise<Response> {
  const headers = new Headers(init.headers);
  const t = getToken();
  if (t) headers.set("Authorization", `Bearer ${t}`);
  const res = await fetch(`/api${path}`, { ...init, headers });
  if (res.status === 401 && t && !path.startsWith("/auth/login")) {
    setToken(null);
    window.location.href = "/login";
  }
  if (!res.ok) {
    let msg = res.statusText;
    try { msg = detailToText((await res.json()).detail); } catch { /* corps non JSON */ }
    throw new ApiError(res.status, msg);
  }
  return res;
}

export async function api<T>(path: string, method = "GET", body?: unknown): Promise<T> {
  const res = await raw(path, {
    method,
    headers: body !== undefined ? { "Content-Type": "application/json" } : undefined,
    body: body !== undefined ? JSON.stringify(body) : undefined,
  });
  return res.status === 204 ? (undefined as T) : res.json();
}

export async function login(email: string, password: string): Promise<string> {
  const res = await raw("/auth/login", { method: "POST", body: new URLSearchParams({ username: email, password }) });
  return (await res.json()).access_token;
}

export async function upload<T>(path: string, files: FileList | File[]): Promise<T> {
  const fd = new FormData();
  Array.from(files).forEach((f) => fd.append("files", f));
  return (await raw(path, { method: "POST", body: fd })).json();
}

/** Télécharge un fichier protégé par JWT : l'ouvre (inline) ou l'enregistre. */
export async function fetchFile(path: string, filename: string, mode: "open" | "save") {
  const blob = await (await raw(path)).blob();
  const url = URL.createObjectURL(blob);
  if (mode === "open") {
    window.open(url, "_blank");
  } else {
    const a = document.createElement("a");
    a.href = url; a.download = filename; a.click();
  }
  setTimeout(() => URL.revokeObjectURL(url), 60_000);
}

export const num = (v: string | number) => Number(v);
const eur = new Intl.NumberFormat("fr-FR", { style: "currency", currency: "EUR" });
export const fmt = (v: string | number) => eur.format(Number(v));
export const fmtPct = (v: string | number) => `${Number(v).toFixed(1).replace(".", ",")} %`;
