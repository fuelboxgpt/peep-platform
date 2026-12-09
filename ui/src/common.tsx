import { useCallback, useEffect, useState, type FormEvent, type ReactNode } from "react";
import { ApiError } from "./api";

export type Loaded<T> = { data: T | null; error: ApiError | Error | null; loading: boolean; reload: () => void;
  /** The key whose answer `data` / `error` are. While a new key is loading, the previous key's answer is still held. */
  forKey?: string | null };

/** Load once per key; `reload` loads again. Old answers that arrive late are dropped. */
export function useLoad<T>(load: () => Promise<T>, key: string): Loaded<T> {
  const [state, setState] = useState<{ data: T | null; error: ApiError | Error | null; loading: boolean; forKey: string | null }>(
    { data: null, error: null, loading: true, forKey: null });
  const [tick, setTick] = useState(0);
  useEffect(() => {
    let live = true;
    setState((s) => ({ ...s, loading: true }));
    load().then((data) => live && setState({ data, error: null, loading: false, forKey: key }),
      (error: Error) => live && setState({ data: null, error, loading: false, forKey: key }));
    return () => { live = false; };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [key, tick]);
  const reload = useCallback(() => setTick((t) => t + 1), []);
  return { ...state, reload };
}

/** The answer for `key` only: while another key's answer is still held, this reads as "loading", so an answer is never
 *  shown under a reference it was not given for (PR-UI02-001, -006). */
export function settled<T>(l: Loaded<T>, key: string): Loaded<T> {
  return l.forKey === key ? l : { data: null, error: null, loading: true, reload: l.reload, forKey: key };
}

export function ErrorBox({ error }: { error: ApiError | Error | null }) {
  if (!error) return null;
  const p = error instanceof ApiError ? error.problem : null;
  return (
    <div className="error" role="alert">
      <strong>{p ? p.code : "Error"}</strong>: {error.message}
      {/* PEEP's specific text, when it differs from the general message (the general one can lack the names) */}
      {p?.detail && p.detail !== error.message && <div>{p.detail}</div>}
      {p?.field_errors && p.field_errors.length > 0 && (
        <ul>{p.field_errors.map((f, i) => <li key={i}>{f.path}: {f.message}</li>)}</ul>
      )}
      {p?.correlation_id && <div className="muted small">Reference {p.correlation_id}</div>}
    </div>
  );
}

export function FixtureBadge({ title }: { title?: string }) {
  return <span className="badge fixture" title={title ?? "Built on FIXTURE test data: not for real design decisions"}>FIXTURE</span>;
}

export function StateBadge({ state }: { state: string }) {
  return <span className={"badge state-" + state.toLowerCase()}>{state.replace("_", " ")}</span>;
}

/** Shows a value as given; a missing value is "UNKNOWN", never a guessed default. */
export function Value({ v }: { v: string | number | null | undefined }) {
  return v === null || v === undefined || v === "" ? <span className="unknown">UNKNOWN</span> : <>{String(v)}</>;
}

export function when(iso: string | null): string | null {
  return iso ? new Date(iso).toLocaleString("en-GB", { dateStyle: "medium", timeStyle: "short" }) : null;
}

/** A small create form: fields are required text inputs; errors from the API are shown under it. */
export function CreateForm({ title, fields, submit, onDone }: {
  title: string;
  fields: { name: string; label: string; hint?: string }[];
  submit: (values: Record<string, string>) => Promise<unknown>;
  onDone: () => void;
}) {
  const [values, setValues] = useState<Record<string, string>>({});
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<Error | null>(null);
  async function on(e: FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      await submit(values);
      setValues({});
      onDone();
    } catch (err) {
      setError(err as Error);
    } finally {
      setBusy(false);
    }
  }
  return (
    <form className="card form" onSubmit={on} aria-label={title}>
      <h3>{title}</h3>
      {fields.map((f) => (
        <label key={f.name}>
          <span>{f.label}</span>
          <input name={f.name} required value={values[f.name] ?? ""} placeholder={f.hint}
            onChange={(e) => setValues({ ...values, [f.name]: e.target.value })} />
        </label>
      ))}
      <button type="submit" disabled={busy}>{busy ? "Saving…" : "Create"}</button>
      <ErrorBox error={error} />
    </form>
  );
}

export function Crumbs({ children }: { children: ReactNode }) {
  return <nav className="crumbs" aria-label="Breadcrumb">{children}</nav>;
}
