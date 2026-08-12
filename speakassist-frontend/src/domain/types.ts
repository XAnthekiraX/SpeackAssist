export type InterviewLanguage = "auto" | "en" | "pt";

export type AnswerLevel = "a1" | "a2" | "b1" | "b2" | "c1" | "c2";

export type SessionStatus = "active" | "ended";

export type SuggestionStatus = "idle" | "thinking" | "ready" | "failed";

export type ExportStatus = "idle" | "done";

export type SpeakerRole = "interviewer" | "user";

export type TranslationMode = "latest" | "all";

export interface ModelInfo {
  name: string;
  sizeBytes: number;
  family: string;
  modifiedAt: string;
}

export interface SessionCreatePayload {
  preSessionContext: string;
  language: InterviewLanguage;
  model: string;
  answerLevel: AnswerLevel | null;
}

export interface SessionStatusResponse {
  sessionId: string;
  status: SessionStatus;
  startTime: string;
  endTime: string | null;
  language: string;
  model: string;
  questionCount: number;
  segmentCount: number;
}

export interface ExportResponse {
  exportPath: string;
  fileName: string;
}

export interface ConfigResponse {
  allowedLanguages: string[];
  maxContextQuestions: number;
}

export interface TranscriptSegment {
  segmentId: string;
  text: string;
  language: string;
  speaker: SpeakerRole;
  startTime: number;
  endTime: number;
  translatedText?: string | null;
  // Frontend-only marker: increments every time the speaker toggle changes,
  // so bubbles split on speaker turns even when a turn produced no segments.
  turn?: number;
}

export interface Question {
  questionId: string;
  text: string;
  language: string | null;
  translatedText?: string | null;
  answer?: string | null;
  translatedAnswer?: string | null;
}

export interface SuggestedAnswer {
  questionId: string;
  translatedText: string;
  answer: string;
  translatedAnswer: string;
}

export interface Session {
  sessionId: string;
  status: SessionStatus;
  language: string;
  model: string;
  startTime: string | null;
  endTime: string | null;
  segments: TranscriptSegment[];
  questions: Question[];
  suggestion: SuggestedAnswer | null;
  suggestionStatus: SuggestionStatus;
  lastError: string | null;
  speaker: SpeakerRole;
  translationMode: TranslationMode;
}

export interface SessionSummary {
  questionCount: number;
  segmentCount: number;
  language: string;
  model: string;
}

export type EventType =
  | "transcript_segment"
  | "segment_translated"
  | "question_detected"
  | "suggestion_ready"
  | "suggestion_failed"
  | "session_ended"
  | "error";

export interface ServerEvent {
  event: EventType;
  session_id?: string | null;
  segment_id?: string;
  text?: string;
  language?: string | null;
  speaker?: SpeakerRole;
  start_time?: number;
  end_time?: number;
  question_id?: string;
  translated_text?: string;
  answer?: string;
  translated_answer?: string;
  error_code?: string;
  code?: string;
  message?: string;
}

export interface ApiError {
  code: string;
  message: string;
  details: Record<string, unknown>;
}
