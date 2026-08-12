import { defaultLocale, getT } from "../../i18n";
import type { SessionSummary as SessionSummaryType } from "../../domain/types";

interface SessionSummaryProps {
  summary: SessionSummaryType;
}

export function SessionSummary({ summary }: SessionSummaryProps) {
  const rows: { label: string; value: string }[] = [
    { label: getT(defaultLocale, "ended.questions"), value: String(summary.questionCount) },
    { label: getT(defaultLocale, "ended.segments"), value: String(summary.segmentCount) },
    { label: getT(defaultLocale, "ended.language"), value: summary.language || "—" },
    { label: getT(defaultLocale, "ended.model"), value: summary.model },
  ];
  return (
    <dl className="flex flex-col gap-1">
      {rows.map((row) => (
        <div key={row.label} className="flex items-baseline justify-between gap-2">
          <dt className="text-body text-text-secondary">{row.label}</dt>
          <dd className="min-w-0 break-words text-right text-body text-text-primary">
            {row.value}
          </dd>
        </div>
      ))}
    </dl>
  );
}