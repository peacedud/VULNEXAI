"use client";
import { useState, useEffect } from "react";
import { api } from "./shared";
export function useResource(path: string, refresh = 0) {
  const [value, set] = useState<{ data?: any; error?: Error; key: string }>({
    key: "",
  });
  const [n, bump] = useState(0);
  const reload = () => bump((i) => i + 1);
  useEffect(() => {
    let active = true;
    if (!path) return;
    function load() {
      api(path)
        .then((data) => {
          if (active) set({ data, key: path });
        })
        .catch((error) => {
          if (active) set({ error, key: path });
        });
    }
    load();
    const timer = refresh ? setInterval(load, refresh) : 0;
    return () => {
      active = false;
      clearInterval(timer);
    };
  }, [path, n, refresh]);
  return { ...(value.key === path ? value : {}), reload };
}
export function Status({ state }: { state: ReturnType<typeof useResource> }) {
  if (state.error)
    return (
      <p role="alert">
        {state.error.message}{" "}
        <button className="underline" onClick={state.reload}>
          Retry
        </button>
      </p>
    );
  return state.data ? null : (
    <div className="skeleton animate-pulse" role="status">
      Loading…
    </div>
  );
}
export function useAction() {
  const [error, fail] = useState(""),
    [busy, set] = useState(false);
  async function run(fn: () => Promise<any>) {
    fail("");
    set(true);
    try {
      await fn();
    } catch (err: any) {
      fail(err.message);
    } finally {
      set(false);
    }
  }
  return { run, busy, error: error ? <p role="alert">{error}</p> : null };
}
