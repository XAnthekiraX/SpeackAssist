import { defaultLocale, getT } from "../i18n";
import type { MouseEvent } from "react";
import { StatusDot } from "./StatusDot";

interface FloatingChipProps {
  sessionActive: boolean;
  onClick: () => void;
  onMouseDown: (event: MouseEvent<HTMLButtonElement>) => void;
  onMouseMove: (event: MouseEvent<HTMLButtonElement>) => void;
  onMouseUp: () => void;
}

export function FloatingChip({
  sessionActive,
  onClick,
  onMouseDown,
  onMouseMove,
  onMouseUp,
}: FloatingChipProps) {
  const label = getT(defaultLocale, "common.viewToggleShow");
  return (
    <button
      type="button"
      onClick={onClick}
      onMouseDown={onMouseDown}
      onMouseMove={onMouseMove}
      onMouseUp={onMouseUp}
      aria-label={label}
      title={label}
      className="chip-elevation focus-ring relative flex h-14 w-14 items-center justify-center rounded-full bg-background backdrop-blur-[12px] transition-all duration-200 hover:scale-105 hover:bg-surface-hover hover:shadow-chip-hover active:scale-95"
    >
      <span className="absolute right-1.5 top-1.5">
        <StatusDot active={sessionActive} />
      </span>
      <svg
        width="20"
        height="20"
        viewBox="0 0 16 16"
        fill="none"
        stroke="currentColor"
        strokeWidth="1.5"
        strokeLinecap="round"
        strokeLinejoin="round"
        className="text-text-primary"
        aria-hidden="true"
      >
        <path d="M2.5 3.5h11v7h-5l-2.5 2.5V10.5h-3.5z" />
      </svg>
    </button>
  );
}