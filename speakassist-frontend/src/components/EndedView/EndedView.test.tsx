import { describe, expect, it, vi } from "vitest";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { HttpRequestError } from "../../api/client";
import type { Question } from "../../domain/types";
import { EndedView } from "./EndedView";

const summary = { questionCount: 2, segmentCount: 5, language: "es", model: "qwen" };
const lastQuestion: Question = {
  questionId: "q1",
  text: "What is your experience?",
  language: "en",
  translatedText: "¿Cuál es tu experiencia?",
  answer: "I have solid experience with Node.js.",
  translatedAnswer: "Tengo experiencia sólida con Node.js.",
};

describe("EndedView", () => {
  it("renders summary and the last question with its suggested answer", () => {
    render(
      <EndedView
        summary={summary}
        lastQuestion={lastQuestion}
        exportStatus="idle"
        onExport={() => undefined}
        onNewSession={() => undefined}
      />,
    );
    expect(screen.getByText("Resumen")).toBeInTheDocument();
    expect(screen.getByText("Última pregunta")).toBeInTheDocument();
    expect(screen.getByText("¿Cuál es tu experiencia?")).toBeInTheDocument();
    expect(screen.getByText("I have solid experience with Node.js.")).toBeInTheDocument();
    expect(screen.getByText("Tengo experiencia sólida con Node.js.")).toBeInTheDocument();
  });

  it("falls back to the original question text when untranslated", () => {
    render(
      <EndedView
        summary={summary}
        lastQuestion={{ ...lastQuestion, translatedText: null }}
        exportStatus="idle"
        onExport={() => undefined}
        onNewSession={() => undefined}
      />,
    );
    expect(screen.getByText("What is your experience?")).toBeInTheDocument();
  });

  it("shows the not-ended error for SESSION_NOT_ENDED", async () => {
    const onExport = vi.fn().mockRejectedValue(
      new HttpRequestError({ code: "SESSION_NOT_ENDED", message: "not ended", details: {} }),
    );
    render(
      <EndedView
        summary={summary}
        lastQuestion={null}
        exportStatus="idle"
        onExport={onExport}
        onNewSession={() => undefined}
      />,
    );
    fireEvent.click(screen.getByRole("button", { name: "Exportar" }));
    await waitFor(() =>
      expect(screen.getByRole("alert")).toHaveTextContent(
        "La sesión aún no ha terminado",
      ),
    );
  });

  it("shows the generic export error otherwise", async () => {
    const onExport = vi.fn().mockRejectedValue(new HttpRequestError({
      code: "EXPORT_FAILED",
      message: "boom",
      details: {},
    }));
    render(
      <EndedView
        summary={summary}
        lastQuestion={null}
        exportStatus="idle"
        onExport={onExport}
        onNewSession={() => undefined}
      />,
    );
    fireEvent.click(screen.getByRole("button", { name: "Exportar" }));
    await waitFor(() =>
      expect(screen.getByRole("alert")).toHaveTextContent(
        "No se pudo exportar la sesión",
      ),
    );
  });
});
