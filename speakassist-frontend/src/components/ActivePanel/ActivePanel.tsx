import type {
    SpeakerRole,
    SuggestedAnswer,
    SuggestionStatus,
    TranscriptSegment,
    TranslationMode,
} from "../../domain/types";
import { defaultLocale, getT } from "../../i18n";
import { ErrorNotice } from "../ErrorNotice";
import { AssistantBubble } from "./AssistantBubble";
import { ChatView } from "./ChatView";
import { SpeakerToggle } from "./SpeakerToggle";
import { TranslationModeToggle } from "./TranslationModeToggle";

interface ActivePanelProps {
    speaker: SpeakerRole;
    translationMode: TranslationMode;
    suggestion: SuggestedAnswer | null;
    suggestionStatus: SuggestionStatus;
    lastError: string | null;
    segments: TranscriptSegment[];
    onSpeakerChange: (speaker: SpeakerRole) => void;
    onTranslationModeChange: (mode: TranslationMode) => void;
    onStop: () => void;
}

export function ActivePanel({
    speaker,
    translationMode,
    suggestion,
    suggestionStatus,
    lastError,
    segments,
    onSpeakerChange,
    onTranslationModeChange,
    onStop,
}: ActivePanelProps) {
    const showAssistant = speaker === "user" || suggestionStatus !== "idle";
    // A failed toggle (e.g. NO_INTERVIEWER_SEGMENT) or a non-suggestion error
    // is shown above the chat; the suggestion_failed case renders inside the
    // AssistantBubble, so it is not duplicated here.
    const showStandaloneError = lastError !== null && suggestionStatus !== "failed";

    return (
        <div className="flex flex-col gap-2">
            {/* Pinned controls: stay fixed while the transcript scrolls below.
          The -mx-4/-mt-3 bleed the bar over the scroll container's px-4 py-3
          padding (App.tsx) so it reads as a fixed header. */}
            <div className="sticky top-0 z-10 -mx-4 -mt-3 border-b border-border bg-[#0f121c]/95 px-4 pb-2 pt-3 backdrop-blur-[12px]">
                <div className="flex flex-col gap-1.5">
                    <SpeakerToggle value={speaker} onChange={onSpeakerChange} />
                    <TranslationModeToggle value={translationMode} onChange={onTranslationModeChange} />
                </div>
            </div>
            {showStandaloneError ? <ErrorNotice message={lastError ?? ""} /> : null}
            <ChatView segments={segments} translationMode={translationMode} />
            {showAssistant ? (
                <AssistantBubble
                    answer={suggestion?.answer ?? ""}
                    translatedAnswer={suggestion?.translatedAnswer ?? ""}
                    suggestionStatus={suggestionStatus}
                    lastError={lastError}
                />
            ) : null}
            <button
                type="button"
                onClick={onStop}
                className="focus-ring inline-flex items-center justify-center gap-2 self-start rounded-lg border border-danger/40 bg-danger/10 px-4 py-2 text-body font-medium text-danger transition-all hover:border-danger/60 hover:bg-danger/20 hover:shadow-[0_2px_10px_rgba(248,113,113,0.25)] active:brightness-[0.96]"
            >
                <svg width="14" height="14" viewBox="0 0 16 16" fill="currentColor" aria-hidden="true">
                    <rect x="4" y="4" width="8" height="8" rx="1" />
                </svg>
                {getT(defaultLocale, "active.stop")}
            </button>
        </div>
    );
}
