import { useCallback, useRef, useState } from "react";
import {
  startAudioCapture,
  stopAudioCapture,
} from "../api/audioCapture";
import {
  createSession,
  exportSession as exportSessionApi,
  setSpeaker as setSpeakerApi,
  setTranslationMode as setTranslationModeApi,
  stopSession,
} from "../api/sessions";
import type {
  AnswerLevel,
  ExportStatus,
  InterviewLanguage,
  ServerEvent,
  Session,
  SpeakerRole,
  TranslationMode,
} from "../domain/types";
import { useEvents } from "./useEvents";

export interface StartInput {
  context: string;
  language: InterviewLanguage;
  model: string;
  answerLevel: AnswerLevel | null;
}

export interface UseSessionResult {
  session: Session | null;
  exportStatus: ExportStatus;
  start: (input: StartInput) => Promise<void>;
  stop: () => Promise<void>;
  exportSession: () => Promise<void>;
  setSpeaker: (speaker: SpeakerRole) => Promise<void>;
  setTranslationMode: (mode: TranslationMode) => Promise<void>;
  reset: () => void;
}

function appendSegment(session: Session, event: ServerEvent, turn: number): Session {
  return {
    ...session,
    segments: [
      ...session.segments,
      {
        segmentId: String(event.segment_id ?? session.segments.length + 1),
        text: event.text ?? "",
        language: event.language ?? "",
        speaker: event.speaker ?? "interviewer",
        startTime: event.start_time ?? 0,
        endTime: event.end_time ?? 0,
        translatedText: null,
        turn,
      },
    ],
  };
}

function applyTranslation(session: Session, event: ServerEvent): Session {
  const segmentId = String(event.segment_id ?? "");
  return {
    ...session,
    segments: session.segments.map((segment) =>
      segment.segmentId === segmentId
        ? { ...segment, translatedText: event.translated_text ?? null }
        : segment,
    ),
  };
}

function setCurrentQuestion(session: Session, event: ServerEvent): Session {
  const questionId = String(event.question_id ?? session.questions.length + 1);
  const question = {
    questionId,
    text: event.text ?? "",
    language: event.language ?? null,
  };
  return {
    ...session,
    suggestion: null,
    suggestionStatus: "thinking",
    lastError: null,
    questions: [...session.questions.filter((q) => q.questionId !== questionId), question],
  };
}

function setSuggestion(session: Session, event: ServerEvent): Session {
  const questionId = String(event.question_id ?? "");
  const translatedText = event.translated_text ?? "";
  const answer = event.answer ?? "";
  const translatedAnswer = event.translated_answer ?? "";
  return {
    ...session,
    suggestionStatus: "ready",
    lastError: null,
    suggestion: { questionId, translatedText, answer, translatedAnswer },
    questions: session.questions.map((question) =>
      question.questionId === questionId
        ? {
            ...question,
            translatedText,
            answer,
            translatedAnswer,
          }
        : question,
    ),
  };
}

export function useSession(): UseSessionResult {
  const [session, setSession] = useState<Session | null>(null);
  const [exportStatus, setExportStatus] = useState<ExportStatus>("idle");
  const sessionRef = useRef<Session | null>(null);
  sessionRef.current = session;
  // Frontend turn counter: increments on every speaker toggle so chat bubbles
  // split per speaker turn even when a turn produced no transcript segments.
  const turnRef = useRef(0);

  const handleEvent = useCallback((event: ServerEvent) => {
    setSession((previous) => {
      if (!previous) {
        return previous;
      }
      switch (event.event) {
        case "transcript_segment":
          return appendSegment(previous, event, turnRef.current);
        case "segment_translated":
          return applyTranslation(previous, event);
        case "question_detected":
          return setCurrentQuestion(previous, event);
        case "suggestion_ready":
          return setSuggestion(previous, event);
        case "suggestion_failed":
          return {
            ...previous,
            suggestionStatus: "failed",
            lastError: event.message ?? "",
          };
        case "session_ended":
          void stopAudioCapture();
          return { ...previous, status: "ended" };
        case "error":
          return { ...previous, lastError: event.message ?? "" };
        default:
          return previous;
      }
    });
  }, []);

  useEvents({
    sessionId: session?.sessionId ?? null,
    active: session?.status === "active",
    onEvent: handleEvent,
  });

  const start = useCallback(async (input: StartInput) => {
    turnRef.current = 0;
    const response = await createSession({
      preSessionContext: input.context,
      language: input.language,
      model: input.model,
      answerLevel: input.answerLevel,
    });
    setExportStatus("idle");
    const newSession: Session = {
      sessionId: response.sessionId,
      status: response.status,
      language: response.language,
      model: response.model,
      startTime: response.startTime,
      endTime: response.endTime,
      segments: [],
      questions: [],
      suggestion: null,
      suggestionStatus: "idle",
      lastError: null,
      speaker: "interviewer",
      translationMode: "all",
    };
    setSession(newSession);
    void startAudioCapture(newSession.sessionId).catch((error: unknown) => {
      const message = error instanceof Error ? error.message : String(error);
      setSession((previous) =>
        previous && previous.sessionId === newSession.sessionId
          ? { ...previous, lastError: message }
          : previous,
      );
    });
  }, []);

  const stop = useCallback(async () => {
    const current = sessionRef.current;
    if (!current) {
      return;
    }
    void stopAudioCapture();
    const response = await stopSession(current.sessionId);
    setSession((previous) =>
      previous && previous.sessionId === current.sessionId
        ? {
            ...previous,
            status: response.status,
            endTime: response.endTime,
            language: response.language,
            model: response.model,
          }
        : previous,
    );
  }, []);

  const exportSession = useCallback(async () => {
    const current = sessionRef.current;
    if (!current) {
      return;
    }
    await exportSessionApi(current.sessionId);
    setExportStatus("done");
  }, []);

  const setSpeaker = useCallback(async (speaker: SpeakerRole) => {
    const current = sessionRef.current;
    if (!current) {
      return;
    }
    // Optimistic update; on failure the last error is surfaced and the state
    // stays as-is (the backend rejected the switch, e.g. NO_INTERVIEWER_SEGMENT).
    // The turn is bumped optimistically too: a rejected switch is benign for
    // grouping (the only rejection, NO_INTERVIEWER_SEGMENT, happens when there
    // is no interviewer bubble to merge into), and bumping later would race
    // with segments already tagged with the new speaker by the backend.
    if (current.speaker !== speaker) {
      turnRef.current += 1;
    }
    setSession((previous) =>
      previous && previous.sessionId === current.sessionId
        ? { ...previous, speaker }
        : previous,
    );
    try {
      await setSpeakerApi(current.sessionId, speaker);
    } catch (error) {
      const message = error instanceof Error ? error.message : String(error);
      setSession((previous) =>
        previous && previous.sessionId === current.sessionId
          ? { ...previous, lastError: message }
          : previous,
      );
    }
  }, []);

  const setTranslationMode = useCallback(async (mode: TranslationMode) => {
    const current = sessionRef.current;
    if (!current) {
      return;
    }
    setSession((previous) =>
      previous && previous.sessionId === current.sessionId
        ? { ...previous, translationMode: mode }
        : previous,
    );
    try {
      await setTranslationModeApi(current.sessionId, mode);
    } catch (error) {
      const message = error instanceof Error ? error.message : String(error);
      setSession((previous) =>
        previous && previous.sessionId === current.sessionId
          ? { ...previous, lastError: message }
          : previous,
      );
    }
  }, []);

  const reset = useCallback(() => {
    setExportStatus("idle");
    setSession(null);
  }, []);

  return {
    session,
    exportStatus,
    start,
    stop,
    exportSession,
    setSpeaker,
    setTranslationMode,
    reset,
  };
}