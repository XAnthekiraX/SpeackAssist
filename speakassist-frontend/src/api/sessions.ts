import type {
  ExportResponse,
  InterviewLanguage,
  SessionCreatePayload,
  SessionStatusResponse,
  SpeakerRole,
  TranslationMode,
} from "../domain/types";
import { httpRequestOrNetwork } from "./client";

interface RawSessionStatusResponse {
  session_id: string;
  status: "active" | "ended";
  start_time: string;
  end_time: string | null;
  language: string;
  model: string;
  question_count: number;
  segment_count: number;
}

interface RawExportResponse {
  export_path: string;
  file_name: string;
}

function mapSessionStatus(raw: RawSessionStatusResponse): SessionStatusResponse {
  return {
    sessionId: raw.session_id,
    status: raw.status,
    startTime: raw.start_time,
    endTime: raw.end_time,
    language: raw.language,
    model: raw.model,
    questionCount: raw.question_count,
    segmentCount: raw.segment_count,
  };
}

function mapExport(raw: RawExportResponse): ExportResponse {
  return {
    exportPath: raw.export_path,
    fileName: raw.file_name,
  };
}

function languageToBackend(language: InterviewLanguage): string | null {
  return language === "auto" ? null : language;
}

export async function createSession(payload: SessionCreatePayload): Promise<SessionStatusResponse> {
  const raw = await httpRequestOrNetwork<RawSessionStatusResponse>("/api/v1/sessions", {
    method: "POST",
    body: JSON.stringify({
      pre_session_context: payload.preSessionContext,
      language: languageToBackend(payload.language),
      model: payload.model,
      answer_level: payload.answerLevel,
    }),
  });
  return mapSessionStatus(raw);
}

export async function stopSession(sessionId: string): Promise<SessionStatusResponse> {
  const raw = await httpRequestOrNetwork<RawSessionStatusResponse>(
    `/api/v1/sessions/${sessionId}/stop`,
    { method: "POST" },
  );
  return mapSessionStatus(raw);
}

export async function exportSession(sessionId: string): Promise<ExportResponse> {
  const raw = await httpRequestOrNetwork<RawExportResponse>(
    `/api/v1/sessions/${sessionId}/export`,
    { method: "POST" },
  );
  return mapExport(raw);
}

export async function setSpeaker(
  sessionId: string,
  speaker: SpeakerRole,
): Promise<SessionStatusResponse> {
  const raw = await httpRequestOrNetwork<RawSessionStatusResponse>(
    `/api/v1/sessions/${sessionId}/speaker`,
    { method: "POST", body: JSON.stringify({ speaker }) },
  );
  return mapSessionStatus(raw);
}

export async function setTranslationMode(
  sessionId: string,
  mode: TranslationMode,
): Promise<SessionStatusResponse> {
  const raw = await httpRequestOrNetwork<RawSessionStatusResponse>(
    `/api/v1/sessions/${sessionId}/translation-mode`,
    { method: "POST", body: JSON.stringify({ mode }) },
  );
  return mapSessionStatus(raw);
}