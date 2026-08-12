import { useEffect, useRef } from "react";
import type { SpeakerRole, TranscriptSegment, TranslationMode } from "../../domain/types";
import { defaultLocale, getT } from "../../i18n";
import { ChatBubble } from "./ChatBubble";

// Mirrors the backend PAUSE_QUESTION_THRESHOLD_MS (1500 ms): a gap longer than
// this between consecutive segments ends the bubble (silence), matching the
// backend's turn boundary for "latest" bubble translation.
const PAUSE_SPLIT_SECONDS = 1.5;

interface ChatViewProps {
  segments: TranscriptSegment[];
  translationMode?: TranslationMode;
}

interface Bubble {
  speaker: SpeakerRole;
  text: string;
  translation: string | null;
  startTime: number;
  turn: number;
}

function groupBubbles(segments: TranscriptSegment[]): Bubble[] {
  const bubbles: Bubble[] = [];
  let previousEndTime: number | null = null;
  for (const segment of segments) {
    const turn = segment.turn ?? 0;
    const last = bubbles[bubbles.length - 1];
    const pauseEndedTurn =
      previousEndTime !== null && segment.startTime - previousEndTime > PAUSE_SPLIT_SECONDS;
    // Merge only segments that belong to the same speaker turn AND the same
    // utterance: a speaker toggle (even one that produced no segments) or a
    // long pause must start a fresh bubble instead of overwriting the
    // previous one.
    if (last && !pauseEndedTurn && last.speaker === segment.speaker && last.turn === turn) {
      last.text = `${last.text} ${segment.text}`.trim();
      if (segment.translatedText) {
        last.translation = segment.translatedText;
      }
    } else {
      bubbles.push({
        speaker: segment.speaker,
        text: segment.text,
        translation: segment.translatedText ?? null,
        startTime: segment.startTime,
        turn,
      });
    }
    previousEndTime = segment.endTime;
  }
  return bubbles;
}

export function ChatView({ segments, translationMode = "all" }: ChatViewProps) {
  const scrollRef = useRef<HTMLDivElement | null>(null);
  const bubbles = groupBubbles(segments);

  useEffect(() => {
    const element = scrollRef.current;
    if (element) {
      element.scrollTop = element.scrollHeight;
    }
  }, [bubbles.length, segments.length]);

  // In "latest" mode only the most recent bubble carries a translation; older
  // bubbles are shown without one.
  const showOnlyLastTranslation = translationMode === "latest";

  return (
    <section className="card-surface flex max-h-72 min-h-32 flex-col overflow-hidden">
      <div className="flex items-center justify-between border-b border-border px-3 py-2">
        <span className="text-transcript font-semibold uppercase tracking-wider text-text-secondary">
          {getT(defaultLocale, "active.transcript")}
        </span>
        {segments.length > 0 ? (
          <span className="flex items-center gap-1.5 text-transcript text-text-secondary">
            <span
              className="h-1.5 w-1.5 animate-pulse-dot rounded-full bg-success shadow-[0_0_5px_rgba(52,211,153,0.6)]"
              aria-hidden="true"
            />
            {getT(defaultLocale, "active.transcribing")}
          </span>
        ) : null}
      </div>
      <div ref={scrollRef} className="flex-1 overflow-y-auto px-3 py-2">
        {bubbles.length === 0 ? (
          <p className="py-6 text-center text-transcript text-text-secondary">
            {getT(defaultLocale, "active.transcriptEmpty")}
          </p>
        ) : (
          <ol className="flex flex-col gap-2">
            {bubbles.map((bubble, index) => {
              const isLast = index === bubbles.length - 1;
              const translation =
                showOnlyLastTranslation && !isLast ? null : bubble.translation;
              return (
                <li key={index}>
                  <ChatBubble
                    speaker={bubble.speaker}
                    text={bubble.text}
                    translation={translation}
                    startTime={bubble.startTime}
                  />
                </li>
              );
            })}
          </ol>
        )}
      </div>
    </section>
  );
}
