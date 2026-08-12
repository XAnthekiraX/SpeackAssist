import { useEffect, useRef, useState } from "react";
import { defaultLocale, getT, type LocaleKey } from "../../i18n";
import { captureCombo, comboToString, validateCombo } from "../../hooks/useHotkey";

interface HotkeySettingsProps {
  hotkey: string;
  onChange: (value: string) => void;
  error?: string | null;
}

const reasonKeys: Record<string, LocaleKey> = {
  "missing-modifier": "idle.hotkeyErrorModifier",
  "missing-key": "idle.hotkeyErrorKey",
  invalid: "idle.hotkeyErrorInvalid",
};

export function HotkeySettings({ hotkey, onChange, error }: HotkeySettingsProps) {
  const [open, setOpen] = useState(false);
  const [captured, setCaptured] = useState<string | null>(null);
  const [captureError, setCaptureError] = useState<string | null>(null);
  const popoverRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    if (!open) {
      return;
    }
    popoverRef.current?.focus();

    const onKeyDown = (event: KeyboardEvent) => {
      event.preventDefault();
      if (event.key === "Escape") {
        setOpen(false);
        setCaptured(null);
        setCaptureError(null);
        return;
      }
      const combo = captureCombo(event);
      const validation = validateCombo(combo);
      if (!validation.ok) {
        setCaptured(null);
        setCaptureError(getT(defaultLocale, reasonKeys[validation.reason]));
        return;
      }
      setCaptured(comboToString(combo));
      setCaptureError(null);
    };

    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [open]);

  const handleConfirm = () => {
    if (!captured) {
      setCaptureError(getT(defaultLocale, "idle.hotkeyErrorKey"));
      return;
    }
    onChange(captured);
    setOpen(false);
    setCaptured(null);
    setCaptureError(null);
  };

  return (
    <div className="flex flex-col gap-1">
      <label
        htmlFor="hotkey-field"
        className="text-body font-medium text-text-primary"
      >
        {getT(defaultLocale, "idle.hotkeyLabel")}
      </label>
      <span id="hotkey-field" className="inline-flex items-center gap-2">
        <kbd className="rounded-lg border border-border bg-surface px-2 py-1 text-body text-text-primary">
          {hotkey}
        </kbd>
        <button
          type="button"
          onClick={() => setOpen(true)}
          aria-expanded={open}
          aria-controls="hotkey-popover"
          className="focus-ring rounded-lg border border-border bg-surface px-3 py-1.5 text-body font-medium text-text-secondary transition-colors hover:bg-surface-hover hover:text-text-primary"
        >
          {getT(defaultLocale, "idle.hotkeyButton")}
        </button>
      </span>
      {open ? (
        <div
          ref={popoverRef}
          id="hotkey-popover"
          tabIndex={-1}
          role="dialog"
          aria-label={getT(defaultLocale, "idle.hotkeyLabel")}
          className="card-surface mt-1 flex flex-col gap-2 p-3"
        >
          <p className="text-transcript text-text-secondary">
            {getT(defaultLocale, "idle.hotkeyPrompt")}
          </p>
          <p
            aria-live="polite"
            className="rounded-lg border border-border bg-background px-2 py-1.5 text-center text-body text-text-primary"
          >
            {captured ?? hotkey}
          </p>
          {captureError || error ? (
            <span className="text-transcript text-danger" role="alert">
              {captureError ?? error}
            </span>
          ) : null}
          <div className="flex justify-end gap-2">
            <button
              type="button"
              onClick={() => {
                setOpen(false);
                setCaptured(null);
                setCaptureError(null);
              }}
              className="focus-ring rounded-lg px-3 py-1 text-body text-text-secondary transition-colors hover:text-text-primary"
            >
              {getT(defaultLocale, "idle.hotkeyCancel")}
            </button>
            <button
              type="button"
              onClick={handleConfirm}
              disabled={captured === null}
              className="focus-ring rounded-lg bg-accent px-3 py-1 text-body font-medium text-white shadow-accent-soft transition-all hover:bg-accent/90 hover:shadow-glow disabled:opacity-50 disabled:hover:shadow-accent-soft"
            >
              {getT(defaultLocale, "idle.hotkeyConfirm")}
            </button>
          </div>
        </div>
      ) : null}
      {error && !open ? (
        <span className="text-transcript text-danger">{error}</span>
      ) : null}
    </div>
  );
}