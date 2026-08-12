import { defaultLocale, getT } from "../i18n";

interface ToggleButtonProps {
  visible?: boolean;
  onClick: () => void;
}

export function ToggleButton({ visible = true, onClick }: ToggleButtonProps) {
  const label = getT(
    defaultLocale,
    visible ? "common.viewToggleHide" : "common.viewToggleShow",
  );
  return (
    <button
      type="button"
      onClick={onClick}
      aria-label={label}
      title={label}
      className="focus-ring flex items-center justify-center rounded-lg p-2 text-text-secondary transition-colors hover:bg-surface-hover hover:text-text-primary"
    >
      <svg
        width="16"
        height="16"
        viewBox="0 0 16 16"
        fill="none"
        stroke="currentColor"
        strokeWidth="1.5"
        strokeLinecap="round"
        strokeLinejoin="round"
        aria-hidden="true"
      >
        {visible ? (
          <>
            <path d="M8 2v12" />
            <path d="M3 7l5 5 5-5" />
          </>
        ) : (
          <>
            <path d="M8 2v12" />
            <path d="M13 7L8 12 3 7" />
          </>
        )}
      </svg>
    </button>
  );
}