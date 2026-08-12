import { defaultLocale, getT } from "../i18n";

export function ThinkingIndicator() {
  return (
    <span
      role="status"
      aria-live="polite"
      data-testid="thinking-indicator"
      className="inline-flex items-center gap-2 text-body font-medium text-warning"
    >
      <span className="flex gap-1" aria-hidden="true">
        <span className="h-1.5 w-1.5 animate-dot-wave rounded-full bg-current" />
        <span className="h-1.5 w-1.5 animate-dot-wave rounded-full bg-current [animation-delay:150ms]" />
        <span className="h-1.5 w-1.5 animate-dot-wave rounded-full bg-current [animation-delay:300ms]" />
      </span>
      {getT(defaultLocale, "active.thinking")}
    </span>
  );
}