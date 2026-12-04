import { createContext, useCallback, useContext, useEffect, useState, type ReactNode } from "react";
import { api, getToken, setToken } from "./api";
import type { Basis, User } from "./types";

interface Ctx {
  user: User | null;
  ready: boolean;
  isAdmin: boolean;
  years: number[];
  year: number | null;
  setYear: (y: number) => void;
  refreshYears: () => Promise<number[]>;
  basis: Basis;
  setBasis: (b: Basis) => void;
  logout: () => void;
  reloadUser: () => Promise<void>;
}
const C = createContext<Ctx>(null as unknown as Ctx);
export const useApp = () => useContext(C);

export function AppProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [ready, setReady] = useState(false);
  const [years, setYears] = useState<number[]>([]);
  const [year, setYearState] = useState<number | null>(null);
  const [basis, setBasis] = useState<Basis>("ht");

  const refreshYears = useCallback(async () => {
    const ys = (await api<{ year: number }[]>("/years")).map((y) => y.year);
    setYears(ys);
    setYearState((cur) => (cur && ys.includes(cur) ? cur : ys.includes(new Date().getFullYear()) ? new Date().getFullYear() : ys[0] ?? null));
    return ys;
  }, []);

  const reloadUser = useCallback(async () => {
    if (!getToken()) { setUser(null); setReady(true); return; }
    try {
      setUser(await api<User>("/auth/me"));
      await refreshYears();
    } catch { setToken(null); setUser(null); }
    setReady(true);
  }, [refreshYears]);

  useEffect(() => { reloadUser(); }, [reloadUser]);

  const logout = () => { setToken(null); setUser(null); window.location.href = "/login"; };
  return (
    <C.Provider value={{ user, ready, isAdmin: user?.role === "ADMIN_GESTIONNAIRE", years, year, setYear: setYearState,
      refreshYears, basis, setBasis, logout, reloadUser }}>
      {children}
    </C.Provider>
  );
}
