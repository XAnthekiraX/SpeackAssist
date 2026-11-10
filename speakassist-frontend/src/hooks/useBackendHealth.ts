import { useCallback, useEffect, useRef, useState } from "react";
import { getConfig } from "../api/config";

export type BackendHealthStatus = "checking" | "ready" | "unavailable";

export interface UseBackendHealthResult {
  status: BackendHealthStatus;
  retry: () => Promise<void>;
}

const RETRY_INTERVAL_MS = 500;
const MAX_RETRIES = 5;

export function useBackendHealth(onReady?: () => void): UseBackendHealthResult {
  const [status, setStatus] = useState<BackendHealthStatus>("checking");
  const onReadyRef = useRef(onReady);

  const check = useCallback(async () => {
    for (let attempt = 0; attempt <= MAX_RETRIES; attempt++) {
      try {
        await getConfig();
        setStatus("ready");
        onReadyRef.current?.();
        return;
      } catch {
        if (attempt === MAX_RETRIES) {
          setStatus("unavailable");
          return;
        }
        await new Promise<void>((resolve) => setTimeout(resolve, RETRY_INTERVAL_MS));
      }
    }
  }, []);

  useEffect(() => {
    void check();
  }, [check]);

  return {
    status,
    retry: check,
  };
}
