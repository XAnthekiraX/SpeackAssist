import type { SuggestionStatus } from "../../domain/types";
import { defaultLocale, getT } from "../../i18n";
import { ErrorNotice } from "../ErrorNotice";
import { ThinkingIndicator } from "../ThinkingIndicator";

interface AssistantBubbleProps {
  answer: string;
  translatedAnswer: string;
  suggestionStatus: SuggestionStatus;
  lastError: string | null;
}

export function AssistantBubble({
  answer,
  translatedAnswer,
  suggestionStatus,
  lastError,
}: AssistantBubbleProps) {
  return (
    <section
      aria-live="polite"
      className="mx-auto w-full max-w-[85%] animate-bubble-in rounded-xl rounded-tl-sm border border-accent/40 bg-accent/10 px-3 py-2"
    >
      <div className="mb-1 flex items-center gap-1.5">
        <svg
          width="14"
          height="14"
          viewBox="0 0 16 16"
          fill="none"
          stroke="currentColor"
          strokeWidth="1.5"
          strokeLinecap="round"
          strokeLinejoin="round"
          className="text-accent"
          aria-hidden="true"
        >
          <path d="M8 1.5a2 2 0 0 1 2 2v1.75L14 3v10l-4-2.25V12.5a2 2 0 0 1-2 2 2 2 0 0 1-2-2v-7.5a2 2 0 0 1 2-2z" />
        </svg>
        <span className="text-transcript font-semibold text-accent">
          {getT(defaultLocale, "active.assistant")}
        </span>
      </div>
      {(() => {
        switch (suggestionStatus) {
          case "thinking":
            return <ThinkingIndicator />;
          case "failed":
            return <ErrorNotice message={lastError ?? ""} />;
          case "ready":
            return (
              <div aria-label={getT(defaultLocale, "active.suggestedAnswer")} className="flex flex-col gap-1.5">
                <p className="min-w-0 break-words text-body text-text-primary">{answer}</p>
                {translatedAnswer ? (
                  <p className="min-w-0 break-words border-t border-accent/20 pt-1 text-body text-text-secondary">
                    {translatedAnswer}
                  </p>
                ) : null}
              </div>
            );
          default:
            return <span className="min-h-5" />;
        }
      })()}
    </section>
  );
}
