import { useState } from "react";
import { HttpRequestError } from "../../api/client";
import { defaultLocale, getT } from "../../i18n";
import type { Question, SessionSummary } from "../../domain/types";
import { ActionRow } from "./ActionRow";
import { SessionSummary as SessionSummaryCard } from "./SessionSummary";

interface EndedViewProps {
  summary: SessionSummary;
  lastQuestion: Question | null;
  exportStatus: "idle" | "done";
  onExport: () => void | Promise<void>;
  onNewSession: () => void;
}

export function EndedView({
  summary,
  lastQuestion,
  exportStatus,
  onExport,
  onNewSession,
}: EndedViewProps) {
  const [exportError, setExportError] = useState<string | null>(null);

  const handleExport = async () => {
    setExportError(null);
    try {
      await onExport();
    } catch (error) {
      if (error instanceof HttpRequestError && error.code === "SESSION_NOT_ENDED") {
        setExportError(getT(defaultLocale, "ended.notEndedError"));
      } else {
        setExportError(getT(defaultLocale, "ended.exportError"));
      }
    }
  };

  return (
    <div className="flex flex-col gap-2">
      <section className="card-surface flex flex-col gap-2 px-3 py-2.5">
        <h2 className="text-transcript font-semibold uppercase tracking-wider text-text-secondary">
          {getT(defaultLocale, "ended.summary")}
        </h2>
        <SessionSummaryCard summary={summary} />
      </section>
      {lastQuestion ? (
        <section className="card-surface flex flex-col gap-2 px-3 py-2.5">
          <h2 className="text-transcript font-semibold uppercase tracking-wider text-text-secondary">
            {getT(defaultLocale, "ended.lastQuestion")}
          </h2>
          <p className="min-w-0 break-words text-question font-semibold text-accent">
            {lastQuestion.translatedText ?? lastQuestion.text}
          </p>
          {lastQuestion.answer ? (
            <div className="flex flex-col gap-1 border-t border-border/60 pt-1">
              <p className="min-w-0 break-words text-body text-text-primary">
                {lastQuestion.answer}
              </p>
              {lastQuestion.translatedAnswer ? (
                <p className="min-w-0 break-words text-body text-text-secondary">
                  {lastQuestion.translatedAnswer}
                </p>
              ) : null}
            </div>
          ) : null}
        </section>
      ) : null}
      {exportError ? (
        <div role="alert">
          {exportError}
        </div>
      ) : null}
      <ActionRow
        exportStatus={exportStatus}
        onExport={() => void handleExport()}
        onNewSession={onNewSession}
      />
    </div>
  );
}
