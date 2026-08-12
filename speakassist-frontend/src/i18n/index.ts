import es from "./locales/es.json";
import en from "./locales/en.json";

export type SupportedLocale = "es" | "en";

type FlatLocale = typeof es;
type Section = keyof FlatLocale;

export type LocaleKey = {
  [K in Section]: `${K & string}.${keyof FlatLocale[K] & string}`;
}[Section];

const messages: Record<SupportedLocale, FlatLocale> = {
  es,
  en,
};

export const defaultLocale: SupportedLocale = "es";

function lookup(locale: FlatLocale, key: LocaleKey): string | undefined {
  const [section, sub] = key.split(".") as [Section, keyof FlatLocale[Section]];
  const value = locale[section]?.[sub];
  return typeof value === "string" ? value : undefined;
}

export function getT(
  locale: SupportedLocale,
  key: LocaleKey,
  params?: Record<string, string | number>,
): string {
  const value = lookup(messages[locale], key);
  if (value === undefined) {
    return key;
  }
  if (!params) {
    return value;
  }
  return Object.entries(params).reduce(
    (acc, [name, replacement]) => acc.replace(`{${name}}`, String(replacement)),
    value,
  );
}