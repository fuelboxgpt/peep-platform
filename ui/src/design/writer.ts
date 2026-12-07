// Every design edit sends the version the page last read (If-Match, N-115). If another tab or window changed the design
// in the meantime the API answers 409 REVISION_CONFLICT: the page says so and reloads the latest version (UI-01b,
// owner answer of 2026-12-08 moving this here from UI-01a).
import { useCallback, useState } from "react";
import { ApiError } from "../api";

export type Writer = {
  busy: boolean;
  error: Error | null;
  notice: string | null;
  run: <T>(what: string, call: (ifMatch: string) => Promise<T>) => Promise<T | undefined>;
  clear: () => void;
};

export const CONFLICT_NOTICE = "This design was changed in another tab or window. The page now shows the latest version: " +
  "check it and repeat your change if it is still needed.";

export function useWriter(etag: string | null, reload: () => void): Writer {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<Error | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const run = useCallback(async <T,>(what: string, call: (ifMatch: string) => Promise<T>): Promise<T | undefined> => {
    if (!etag) return undefined;
    setBusy(true);
    setError(null);
    setNotice(null);
    try {
      const out = await call(etag);
      if (out !== undefined) setNotice(what + ": done.");
      return out;
    } catch (e) {
      if (e instanceof ApiError && e.code === "REVISION_CONFLICT") setNotice(CONFLICT_NOTICE);
      else setError(e as Error);
      return undefined;
    } finally {
      setBusy(false);
      reload();                                  // the version changed (or may have): always read it again
    }
  }, [etag, reload]);
  const clear = useCallback(() => { setError(null); setNotice(null); }, []);
  return { busy, error, notice, run, clear };
}
