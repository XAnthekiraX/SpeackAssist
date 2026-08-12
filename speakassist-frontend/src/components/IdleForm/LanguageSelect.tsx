import type { InterviewLanguage } from "../../domain/types";
import { defaultLocale, getT } from "../../i18n";

interface LanguageSelectProps {
    value: InterviewLanguage;
    onChange: (value: InterviewLanguage) => void;
    error?: string | null;
}

export function LanguageSelect({ value, onChange, error }: LanguageSelectProps) {
    const options: { value: InterviewLanguage; key: "idle.languageAuto" | "idle.languageEn" | "idle.languagePt" }[] = [
        { value: "auto", key: "idle.languageAuto" },
        { value: "en", key: "idle.languageEn" },
        { value: "pt", key: "idle.languagePt" },
    ];

    return (
        <div className="flex flex-col gap-1">
            <label htmlFor="language-field" className="text-body font-medium text-text-primary">
                {getT(defaultLocale, "idle.translationLabel")}
            </label>
            <div className="flex flex-wrap items-center gap-2">
                <span className="text-transcript text-text-secondary">{getT(defaultLocale, "idle.fromLabel")}</span>
                <select
                    id="language-field"
                    value={value}
                    onChange={event => onChange(event.target.value as InterviewLanguage)}
                    aria-invalid={error ? true : undefined}
                    aria-describedby={error ? "language-field-error" : undefined}
                    className="focus-ring flex-1 min-w-0 rounded-lg border border-border bg-surface px-3 py-2 text-body text-text-primary"
                >
                    {options.map(option => (
                        <option key={option.value} value={option.value}>
                            {getT(defaultLocale, option.key)}
                        </option>
                    ))}
                </select>
                <span className="text-transcript text-text-secondary" aria-hidden="true">
                    →
                </span>
                <span className="text-transcript text-text-secondary">
                    {getT(defaultLocale, "idle.toLabel")}: {getT(defaultLocale, "idle.languageToEs")}
                </span>
            </div>
            {error ? (
                <span id="language-field-error" className="text-transcript text-danger">
                    {error}
                </span>
            ) : null}
        </div>
    );
}
