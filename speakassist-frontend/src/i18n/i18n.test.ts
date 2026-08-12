import { describe, expect, it } from "vitest";
import { getT, defaultLocale } from "./index";
import es from "./locales/es.json";
import en from "./locales/en.json";

type FlatLocale = typeof es;
type Section = keyof FlatLocale;

function flattenKeys(locale: FlatLocale): string[] {
  const keys: string[] = [];
  for (const [section, values] of Object.entries(locale) as [Section, FlatLocale[Section]][]) {
    for (const sub of Object.keys(values)) {
      keys.push(`${section}.${sub}`);
    }
  }
  return keys.sort();
}

describe("i18n", () => {
  it("returns Spanish strings by default", () => {
    expect(getT(defaultLocale, "idle.start")).toBe("Iniciar sesión");
    expect(getT(defaultLocale, "active.thinking")).toBe("Pensando…");
    expect(getT(defaultLocale, "app.title")).toBe("SpeakAssist");
  });

  it("returns the key itself when the key is missing", () => {
    expect(getT(defaultLocale, "common.missingKey" as never)).toBe("common.missingKey");
  });

  it("interpolates parameters", () => {
    expect(getT(defaultLocale, "idle.contextCounter", { count: 4, max: 10000 })).toBe("4 / 10000");
    expect(getT(defaultLocale, "common.mbFormat", { size: "20.0" })).toBe("20.0 MB");
  });

  it("en.json has the same keys as es.json", () => {
    const esKeys = flattenKeys(es);
    const enKeys = flattenKeys(en);
    expect(enKeys).toEqual(esKeys);
  });

  it("uses the documented example values", () => {
    expect(getT(defaultLocale, "idle.contextLabel")).toBe("Contexto pre-sesión");
    expect(getT(defaultLocale, "idle.fromLabel")).toBe("De");
    expect(getT(defaultLocale, "idle.toLabel")).toBe("A");
    expect(getT(defaultLocale, "idle.modelLabel")).toBe("Modelo de IA");
    expect(getT(defaultLocale, "idle.languageAuto")).toBe("Auto (detectar)");
    expect(getT(defaultLocale, "active.question")).toBe("Pregunta");
    expect(getT(defaultLocale, "active.suggestedAnswer")).toBe("Respuesta sugerida");
    expect(getT(defaultLocale, "active.transcript")).toBe("Transcripción");
    expect(getT(defaultLocale, "active.stop")).toBe("Detener");
    expect(getT(defaultLocale, "ended.summary")).toBe("Resumen");
    expect(getT(defaultLocale, "ended.export")).toBe("Exportar");
    expect(getT(defaultLocale, "ended.exported")).toBe("Exportado");
    expect(getT(defaultLocale, "common.connectionError")).toBe(
      "No se pudo conectar con el servicio local",
    );
  });
});