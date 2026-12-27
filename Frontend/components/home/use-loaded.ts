import { useCallback, useEffect, useRef, useState } from "react";
import { api } from "@/lib/api";
import { errorText } from "@/components/ui";

export type Loaded<T> = { data: T | null; error: string; reload: () => Promise<void>; set: (change: (data: T) => T) => void };

/** One API answer with its own error and retry, so a part that fails doesn't empty the
 * rest of the page. A failed reload keeps the data already shown. */
export function useLoaded<T>(path: string): Loaded<T> {
  const [data, setData] = useState<T | null>(null);
  const [error, setError] = useState("");
  const latest = useRef(0);
  const reload = useCallback(async () => {
    const mine = ++latest.current;
    setError("");
    try {
      const answer = await api<T>(path);
      if (mine === latest.current) setData(answer);
    } catch (e) {
      if (mine === latest.current) setError(errorText(e));
    }
  }, [path]);
  useEffect(() => {
    reload();
    return () => {
      latest.current = -1;
    };
  }, [reload]);
  const set = useCallback((change: (data: T) => T) => setData((now) => (now === null ? now : change(now))), []);
  return { data, error, reload, set };
}
