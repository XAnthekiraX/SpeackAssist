import type { SpeakerRole } from "../../domain/types";
import { defaultLocale, getT } from "../../i18n";

interface ChatBubbleProps {
  speaker: SpeakerRole;
  text: string;
  translation: string | null;
  startTime: number;
}

export function formatTime(seconds: number): string {
  const whole = Math.max(0, Math.floor(seconds));
  const minutes = Math.floor(whole / 60);
  const secs = whole % 60;
  return `${String(minutes).padStart(2, "0")}:${String(secs).padStart(2, "0")}`;
}

export function ChatBubble({ speaker, text, translation, startTime }: ChatBubbleProps) {
  const isUser = speaker === "user";
  const name = getT(defaultLocale, isUser ? "active.me" : "active.interviewer");

  return (
    <div className={`flex animate-bubble-in flex-col ${isUser ? "items-end" : "items-start"}`}>
      <div
        className={`max-w-[85%] rounded-xl px-3 py-2 ${
          isUser
            ? "rounded-br-sm border border-accent/40 bg-accent/15"
            : "rounded-bl-sm border border-border bg-surface"
        }`}
      >
        <div className="mb-1 flex items-baseline gap-2">
          <span className="text-transcript font-semibold text-text-primary">{name}</span>
          <span className="text-transcript text-text-secondary">{formatTime(startTime)}</span>
        </div>
        <p className="min-w-0 break-words text-body text-text-primary">{text}</p>
        {translation ? (
          <p className="mt-1 min-w-0 break-words border-t border-border/60 pt-1 text-body text-text-secondary">
            {translation}
          </p>
        ) : null}
      </div>
    </div>
  );
}
