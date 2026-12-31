import { useCallback, useEffect, useRef, useState } from "react";
import { FINAL_STATUSES, POLL_INTERVAL_MS, errorMessage, pollStatus, request } from "../lib/api.js";

const NETWORK_NOTE = "Can't reach the API right now; still checking…";

/**
 * State of one background job (parse or vectorize).
 *
 * On mount it GETs the last run and, if that run is still going, follows it. start()
 * POSTs: a 202 (started) or 409 (already running, perhaps from another tab) both
 * lead to following the run, polling GET until it reaches a final status.
 *
 * phase: "loading" (first GET) | "starting" (POST) | "following" (polling) | "idle".
 */
export function useRun(route, { enabled = true, pollIntervalMs = POLL_INTERVAL_MS } = {}) {
  const [run, setRun] = useState(null);
  const [phase, setPhase] = useState(enabled ? "loading" : "idle");
  const [error, setError] = useState(null);
  const [connectionNote, setConnectionNote] = useState("");
  const stopRef = useRef(null);

  const stop = useCallback(() => {
    stopRef.current?.();
    stopRef.current = null;
  }, []);

  const follow = useCallback(() => {
    stop();
    setPhase("following");
    stopRef.current = pollStatus(route, ({ result, networkError }) => {
      if (networkError) {
        setConnectionNote(NETWORK_NOTE);
        return;
      }
      setConnectionNote("");
      if (!result.ok) {
        setError(errorMessage(result));
        setPhase("idle");
        return;
      }
      setError(null);
      setRun(result.body);
      if (FINAL_STATUSES.has(result.body.status)) setPhase("idle");
    }, { intervalMs: pollIntervalMs });
  }, [route, pollIntervalMs, stop]);

  useEffect(() => {
    if (!enabled) return undefined;
    let cancelled = false;
    request("GET", route)
      .then((result) => {
        if (cancelled) return;
        if (!result.ok) {
          setError(errorMessage(result));
          setPhase("idle");
          return;
        }
        setRun(result.body);
        if (FINAL_STATUSES.has(result.body.status)) setPhase("idle");
        else follow();
      })
      .catch((e) => {
        if (cancelled) return;
        setError(`Couldn't reach the API: ${e.message}`);
        setPhase("idle");
      });
    return () => {
      cancelled = true;
      stop();
    };
  }, [route, enabled, follow, stop]);

  const start = useCallback(async () => {
    setPhase("starting");
    setError(null);
    try {
      const result = await request("POST", route);
      if (result.status === 202 || result.status === 409) {
        follow();
        return;
      }
      setError(errorMessage(result));
    } catch (e) {
      setError(`Couldn't reach the API: ${e.message}`);
    }
    setPhase("idle");
  }, [route, follow]);

  return { run, phase, error, connectionNote, start };
}
