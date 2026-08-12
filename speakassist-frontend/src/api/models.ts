import type { ModelInfo } from "../domain/types";
import { httpRequestOrNetwork } from "./client";

interface RawModelInfo {
  name: string;
  size_bytes: number;
  family: string;
  modified_at: string;
}

function mapModel(raw: RawModelInfo): ModelInfo {
  return {
    name: raw.name,
    sizeBytes: raw.size_bytes,
    family: raw.family,
    modifiedAt: raw.modified_at,
  };
}

export async function getModels(): Promise<ModelInfo[]> {
  const raw = await httpRequestOrNetwork<RawModelInfo[]>("/api/v1/models");
  return raw.map(mapModel);
}