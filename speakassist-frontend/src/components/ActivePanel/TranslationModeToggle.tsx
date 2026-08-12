import type { TranslationMode } from "../../domain/types";
import { defaultLocale, getT } from "../../i18n";

interface TranslationModeToggleProps {
  value: TranslationMode;
  onChange: (mode: TranslationMode) => void;
}

// User-requested order: "Cada segmento" (all) first, then "Solo última" (latest).
const OPTIONS: TranslationMode[] = ["all", "latest"];

export function TranslationModeToggle({ value, onChange }: TranslationModeToggleProps) {
  return (
    <div
      role="group"
      aria-label={getT(defaultLocale, "active.translationModeLabel")}
      className="flex items-center gap-1.5"
    >
      <span className="text-transcript text-text-secondary">
        {getT(defaultLocale, "active.translation")}
      </span>
      <div className="grid grid-cols-2 gap-0.5 rounded-md border border-border bg-surface p-0.5">
        {OPTIONS.map((option) => {
          const active = value === option;
          return (
            <button
              key={option}
              type="button"
              aria-pressed={active}
              onClick={() => onChange(option)}
              className={`focus-ring rounded px-2 py-0.5 text-transcript font-medium transition-all ${
                active
                  ? "bg-text-primary/15 text-text-primary shadow-control-active"
                  : "text-text-secondary hover:bg-surface-hover hover:text-text-primary"
              }`}
            >
              {getT(defaultLocale, option === "latest" ? "active.latestOnly" : "active.everySegment")}
            </button>
          );
        })}
      </div>
    </div>
  );
}
