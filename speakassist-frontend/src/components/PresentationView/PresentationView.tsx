import { defaultLocale, getT } from "../../i18n";
import logo from "../../assets/Logo.png";

interface PresentationViewProps {
  onStart: () => void;
}

export function PresentationView({ onStart }: PresentationViewProps) {
  const startLabel = getT(defaultLocale, "presentation.start");
  return (
    <div className="flex h-full flex-col items-center justify-center gap-4 px-4 py-6 text-center">
      <img
        src={logo}
        alt={getT(defaultLocale, "presentation.logoAlt")}
        className="h-36 w-36 object-contain"
      />
      <p className="max-w-[260px] text-body text-text-secondary">
        {getT(defaultLocale, "presentation.tagline")}
      </p>
      <button
        type="button"
        onClick={onStart}
        aria-label={startLabel}
        className="focus-ring mt-2 inline-flex items-center justify-center gap-2 rounded-lg bg-accent px-4 py-2 text-body font-medium text-white shadow-accent-soft transition-all hover:bg-accent/90 hover:shadow-glow active:brightness-[0.96]"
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
          <path d="M4 3.5l8 4.5-8 4.5z" fill="currentColor" stroke="none" />
        </svg>
        {startLabel}
      </button>
    </div>
  );
}