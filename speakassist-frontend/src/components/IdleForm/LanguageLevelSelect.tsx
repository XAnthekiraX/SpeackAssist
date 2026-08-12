import type { AnswerLevel } from "../../domain/types";
import { defaultLocale, getT } from "../../i18n";

interface LanguageLevelSelectProps {
  value: AnswerLevel | null;
  onChange: (value: AnswerLevel | null) => void;
}

const options: {
  value: AnswerLevel | null;
  key:
    | "idle.levelPlaceholder"
    | "idle.levelA1"
    | "idle.levelA2"
    | "idle.levelB1"
    | "idle.levelB2"
    | "idle.levelC1"
    | "idle.levelC2";
}[] = [
  { value: null, key: "idle.levelPlaceholder" },
  { value: "a1", key: "idle.levelA1" },
  { value: "a2", key: "idle.levelA2" },
  { value: "b1", key: "idle.levelB1" },
  { value: "b2", key: "idle.levelB2" },
  { value: "c1", key: "idle.levelC1" },
  { value: "c2", key: "idle.levelC2" },
];

export function LanguageLevelSelect({ value, onChange }: LanguageLevelSelectProps) {
  return (
    <div className="flex flex-col gap-1">
      <label
        htmlFor="answer-level-field"
        className="text-body font-medium text-text-primary"
      >
        {getT(defaultLocale, "idle.levelLabel")}
      </label>
      <select
        id="answer-level-field"
        value={value ?? ""}
        onChange={(event) => {
          const selected = event.target.value;
          onChange(selected === "" ? null : (selected as AnswerLevel));
        }}
        className="focus-ring flex-1 min-w-0 rounded-lg border border-border bg-surface px-3 py-2 text-body text-text-primary"
      >
        {options.map((option) => (
          <option key={option.key} value={option.value ?? ""}>
            {getT(defaultLocale, option.key)}
          </option>
        ))}
      </select>
      <span className="text-transcript text-text-secondary">
        {getT(defaultLocale, "idle.levelHint")}
      </span>
    </div>
  );
}
