import { useEffect, useRef } from "react";
import { register, unregister } from "@tauri-apps/plugin-global-shortcut";

const MODIFIERS = ["Ctrl", "Alt", "Shift"] as const;
export type Modifier = (typeof MODIFIERS)[number];

const KEY_PATTERN = /^[A-Z0-9]$/;

export interface CapturedCombo {
  modifiers: Modifier[];
  key: string | null;
}

export type HotkeyValidation =
  | { ok: true }
  | { ok: false; reason: "missing-modifier" | "missing-key" | "invalid" };

export function normalizeHotkey(value: string): string {
  return value
    .split("+")
    .map((part) => part.trim())
    .filter(Boolean)
    .join("+");
}

export function comboToString(combo: CapturedCombo): string {
  return [...combo.modifiers, combo.key].filter(Boolean).join("+");
}

export function captureCombo(event: KeyboardEvent): CapturedCombo {
  const modifiers: Modifier[] = [];
  if (event.ctrlKey) modifiers.push("Ctrl");
  if (event.altKey) modifiers.push("Alt");
  if (event.shiftKey) modifiers.push("Shift");

  let key: string | null = null;
  if (KEY_PATTERN.test(event.key)) {
    key = event.key.toUpperCase();
  }

  return { modifiers, key };
}

export function validateCombo(combo: CapturedCombo): HotkeyValidation {
  if (combo.modifiers.length === 0) {
    return { ok: false, reason: "missing-modifier" };
  }
  if (combo.key === null) {
    return { ok: false, reason: "missing-key" };
  }
  if (combo.modifiers.length > 2) {
    return { ok: false, reason: "invalid" };
  }
  return { ok: true };
}

export interface UseHotkeyOptions {
  hotkey: string;
  onToggle: () => void;
}

export function useHotkey({ hotkey, onToggle }: UseHotkeyOptions): void {
  const onToggleRef = useRef(onToggle);
  onToggleRef.current = onToggle;

  useEffect(() => {
    const normalized = normalizeHotkey(hotkey);
    if (normalized.length === 0) {
      return;
    }

    void unregister(normalized).then(() => {
      return register(normalized, (event) => {
        if (event.state === "Pressed") {
          onToggleRef.current();
        }
      });
    });

    return () => {
      void unregister(normalized);
    };
  }, [hotkey]);
}