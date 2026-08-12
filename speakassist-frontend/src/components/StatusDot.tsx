import { defaultLocale, getT } from "../i18n";

interface StatusDotProps {
  active: boolean;
}

export function StatusDot({ active }: StatusDotProps) {
  const label = getT(
    defaultLocale,
    active ? "common.statusActive" : "common.statusInactive",
  );
  return (
    <span
      data-testid="status-dot"
      aria-label={label}
      title={label}
      className={`relative inline-flex h-2.5 w-2.5 shrink-0 items-center justify-center ${
        active ? "text-success" : "text-text-secondary/40"
      }`}
    >
      {active ? (
        <span
          aria-hidden="true"
          className="absolute inline-flex h-full w-full animate-pulse-dot rounded-full bg-current opacity-60"
        />
      ) : null}
      <span
        aria-hidden="true"
        className={`inline-block h-2 w-2 rounded-full bg-current ${
          active ? "shadow-[0_0_6px_rgba(52,211,153,0.6)]" : ""
        }`}
      />
    </span>
  );
}