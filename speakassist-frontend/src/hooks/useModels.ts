import { useCallback, useEffect, useState } from "react";
import { getModels } from "../api/models";
import type { ModelInfo } from "../domain/types";

export interface UseModelsResult {
  models: ModelInfo[] | null;
  error: boolean;
  reload: () => Promise<void>;
}

export function useModels(): UseModelsResult {
  const [models, setModels] = useState<ModelInfo[] | null>(null);
  const [error, setError] = useState(false);

  const load = useCallback(async () => {
    setError(false);
    try {
      const list = await getModels();
      setModels(list);
    } catch {
      setError(true);
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  return { models, error, reload: load };
}