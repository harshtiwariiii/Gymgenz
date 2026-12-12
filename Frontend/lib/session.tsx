"use client";

import { createContext, useContext, useEffect, useState } from "react";
import { api, getToken } from "@/lib/api";
import type { Role, User } from "@/lib/types";

type Session = { user: User | null; loading: boolean; reload: () => void };
const SessionContext = createContext<Session>({ user: null, loading: true, reload: () => undefined });

export function SessionProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [loading, setLoading] = useState(true);
  const [tick, setTick] = useState(0);
  useEffect(() => {
    if (!getToken()) {
      setUser(null);
      setLoading(false);
      return;
    }
    api<User>("/auth/me")
      .then(setUser)
      .catch(() => setUser(null))
      .finally(() => setLoading(false));
  }, [tick]);
  return <SessionContext.Provider value={{ user, loading, reload: () => setTick((n) => n + 1) }}>{children}</SessionContext.Provider>;
}

export const useSession = () => useContext(SessionContext);

export const STAFF: Role[] = ["gym_owner", "receptionist", "trainer"];
export const isStaff = (role?: Role) => !!role && STAFF.includes(role);

/** First page for each role after login. */
export function homeFor(role?: Role) {
  if (role === "super_admin") return "/admin";
  if (role === "member") return "/me";
  if (role === "trainer") return "/members";
  return "/dashboard";
}
