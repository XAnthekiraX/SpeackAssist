import type { ConfigResponse } from "../domain/types";
import { httpRequestOrNetwork } from "./client";

interface RawConfigResponse {
  allowed_languages: string[];
  max_context_questions: number;
}

function mapConfig(raw: RawConfigResponse): ConfigResponse {
  return {
    allowedLanguages: raw.allowed_languages,
    maxContextQuestions: raw.max_context_questions,
  };
}

export async function getConfig(): Promise<ConfigResponse> {
  const raw = await httpRequestOrNetwork<RawConfigResponse>("/api/v1/config");
  return mapConfig(raw);
}