import { defaultLocale, getT } from "../../i18n";

const MAX_CONTEXT_LENGTH = 10000;

interface ContextEditorProps {
  value: string;
  onChange: (value: string) => void;
  onBlur?: () => void;
  error?: string | null;
}

export function ContextEditor({ value, onChange, onBlur, error }: ContextEditorProps) {
  const errorId = "context-field-error";
  return (
    <div className="flex flex-col gap-1">
      <label
        htmlFor="context-field"
        className="text-body font-medium text-text-primary"
      >
        {getT(defaultLocale, "idle.contextLabel")}
      </label>
      <textarea
        id="context-field"
        value={value}
        maxLength={MAX_CONTEXT_LENGTH}
        onChange={(event) => onChange(event.target.value)}
        onBlur={onBlur}
        rows={4}
        aria-invalid={error ? true : undefined}
        aria-describedby={error ? errorId : undefined}
        className="focus-ring resize-none rounded-lg border border-border bg-surface px-3 py-2 text-body text-text-primary placeholder:text-text-secondary/60 min-h-20 min-w-0"
        placeholder={getT(defaultLocale, "idle.contextLabel")}
      />
      <span className="text-transcript text-text-secondary">
        {getT(defaultLocale, "idle.contextCounter", {
          count: value.length,
          max: MAX_CONTEXT_LENGTH,
        })}
      </span>
      {error ? (
        <span id={errorId} className="text-transcript text-danger">
          {error}
        </span>
      ) : null}
    </div>
  );
}