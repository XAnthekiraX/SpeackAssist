import type { SpeakerRole } from "../../domain/types";
import { defaultLocale, getT } from "../../i18n";

interface SpeakerToggleProps {
  value: SpeakerRole;
  onChange: (speaker: SpeakerRole) => void;
}

const OPTIONS: SpeakerRole[] = ["interviewer", "user"];

export function SpeakerToggle({ value, onChange }: SpeakerToggleProps) {
  return (
    <div
      role="group"
      aria-label={getT(defaultLocale, "active.speakerToggle")}
      className="grid grid-cols-2 gap-1 rounded-lg border border-border bg-surface p-1"
    >
      {OPTIONS.map((option) => {
        const active = value === option;
        return (
          <button
            key={option}
            type="button"
            aria-pressed={active}
            onClick={() => onChange(option)}
            className={`focus-ring rounded-md px-3 py-1.5 text-body font-medium transition-all ${
              active
                ? option === "interviewer"
                  ? "bg-text-primary/15 text-text-primary shadow-control-active"
                  : "bg-accent text-white shadow-control-active"
                : "text-text-secondary hover:bg-surface-hover hover:text-text-primary"
            }`}
          >
            {getT(defaultLocale, option === "interviewer" ? "active.interviewer" : "active.me")}
          </button>
        );
      })}
    </div>
  );
}
