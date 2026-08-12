import { useCallback, useEffect, useState } from "react";

const STORAGE_KEY = "speakassist.presentationSeen";

export function usePresentation() {
  const [seen, setSeen] = useState<boolean>(() => {
    try {
      return localStorage.getItem(STORAGE_KEY) === "1";
    } catch {
      return false;
    }
  });

  useEffect(() => {
    if (seen) {
      try {
        localStorage.setItem(STORAGE_KEY, "1");
      } catch {
        // Storage unavailable: keep showing the presentation on next launch.
      }
    }
  }, [seen]);

  const dismiss = useCallback(() => setSeen(true), []);

  return { seen, dismiss };
}