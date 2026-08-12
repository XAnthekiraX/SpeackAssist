import type { ExportStatus } from "../../domain/types";
import { defaultLocale, getT } from "../../i18n";

interface ActionRowProps {
  exportStatus: ExportStatus;
  onExport: () => void;
  onNewSession: () => void;
}

export function ActionRow({ exportStatus, onExport, onNewSession }: ActionRowProps) {
  return (
    <div className="flex flex-wrap items-center gap-2">
      <button
        type="button"
        onClick={onExport}
        className="focus-ring inline-flex items-center gap-2 rounded-lg bg-accent px-4 py-2 text-body font-medium text-white shadow-accent-soft transition-all hover:bg-accent/90 hover:shadow-glow active:brightness-[0.96]"
      >
        <svg
          width="14"
          height="14"
          viewBox="0 0 16 16"
          fill="none"
          stroke="currentColor"
          strokeWidth="1.5"
          strokeLinecap="round"
          strokeLinejoin="round"
          aria-hidden="true"
        >
          <path d="M8 2v8" />
          <path d="M5 7l3 3 3-3" />
          <path d="M3 12v2h10v-2" />
        </svg>
        {exportStatus === "done"
          ? getT(defaultLocale, "ended.exported")
          : getT(defaultLocale, "ended.export")}
      </button>
      <button
        type="button"
        onClick={onNewSession}
        className="focus-ring inline-flex items-center gap-2 rounded-lg border border-border bg-surface px-4 py-2 text-body font-medium text-text-primary transition-colors hover:bg-surface-hover"
      >
        <svg
          width="14"
          height="14"
          viewBox="0 0 16 16"
          fill="none"
          stroke="currentColor"
          strokeWidth="1.5"
          strokeLinecap="round"
          aria-hidden="true"
        >
          <path d="M8 3v10" />
          <path d="M3 8h10" />
        </svg>
        {getT(defaultLocale, "ended.newSession")}
      </button>
    </div>
  );
}