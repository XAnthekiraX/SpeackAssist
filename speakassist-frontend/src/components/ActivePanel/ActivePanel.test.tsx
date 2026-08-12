import { describe, expect, it, vi } from "vitest";
import { fireEvent, render, screen } from "@testing-library/react";
import type { TranscriptSegment } from "../../domain/types";
import { ActivePanel } from "./ActivePanel";

const segment: TranscriptSegment = {
  segmentId: "s1",
  text: "Tell me about yourself.",
  language: "en",
  speaker: "interviewer",
  startTime: 5,
  endTime: 9,
  translatedText: "Cuéntame sobre ti.",
};

describe("ActivePanel", () => {
  it("renders the toggles, chat, and stop button", () => {
    render(
      <ActivePanel
        speaker="interviewer"
        translationMode="latest"
        suggestion={null}
        suggestionStatus="idle"
        lastError={null}
        segments={[segment]}
        onSpeakerChange={() => undefined}
        onTranslationModeChange={() => undefined}
        onStop={() => undefined}
      />,
    );
    expect(screen.getByRole("button", { name: "Entrevistador" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Yo" })).toBeInTheDocument();
    expect(screen.getByText("Tell me about yourself.")).toBeInTheDocument();
    expect(screen.getByText("Cuéntame sobre ti.")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Detener" })).toBeInTheDocument();
  });

  it("calls onStop when the stop button is clicked", () => {
    const onStop = vi.fn();
    render(
      <ActivePanel
        speaker="interviewer"
        translationMode="latest"
        suggestion={null}
        suggestionStatus="idle"
        lastError={null}
        segments={[]}
        onSpeakerChange={() => undefined}
        onTranslationModeChange={() => undefined}
        onStop={onStop}
      />,
    );
    fireEvent.click(screen.getByRole("button", { name: "Detener" }));
    expect(onStop).toHaveBeenCalledTimes(1);
  });

  it("calls onSpeakerChange when toggling to Yo", () => {
    const onSpeakerChange = vi.fn();
    render(
      <ActivePanel
        speaker="interviewer"
        translationMode="latest"
        suggestion={null}
        suggestionStatus="idle"
        lastError={null}
        segments={[]}
        onSpeakerChange={onSpeakerChange}
        onTranslationModeChange={() => undefined}
        onStop={() => undefined}
      />,
    );
    fireEvent.click(screen.getByRole("button", { name: "Yo" }));
    expect(onSpeakerChange).toHaveBeenCalledWith("user");
  });

  it("calls onTranslationModeChange when switching the translation mode", () => {
    const onTranslationModeChange = vi.fn();
    render(
      <ActivePanel
        speaker="interviewer"
        translationMode="latest"
        suggestion={null}
        suggestionStatus="idle"
        lastError={null}
        segments={[]}
        onSpeakerChange={() => undefined}
        onTranslationModeChange={onTranslationModeChange}
        onStop={() => undefined}
      />,
    );
    fireEvent.click(screen.getByRole("button", { name: "Cada segmento" }));
    expect(onTranslationModeChange).toHaveBeenCalledWith("all");
  });

  it("shows the assistant bubble with the suggested answer and its translation", () => {
    render(
      <ActivePanel
        speaker="user"
        translationMode="all"
        suggestion={{
          questionId: "q1",
          translatedText: "¿Cuéntame sobre ti?",
          answer: "I am resilient and proactive.",
          translatedAnswer: "Soy resiliente y proactivo.",
        }}
        suggestionStatus="ready"
        lastError={null}
        segments={[segment]}
        onSpeakerChange={() => undefined}
        onTranslationModeChange={() => undefined}
        onStop={() => undefined}
      />,
    );
    expect(screen.getByText("Asistente IA")).toBeInTheDocument();
    expect(screen.getByText("I am resilient and proactive.")).toBeInTheDocument();
    expect(screen.getByText("Soy resiliente y proactivo.")).toBeInTheDocument();
  });

  it("does not show the assistant bubble while in interviewer mode without a suggestion", () => {
    render(
      <ActivePanel
        speaker="interviewer"
        translationMode="latest"
        suggestion={null}
        suggestionStatus="idle"
        lastError={null}
        segments={[]}
        onSpeakerChange={() => undefined}
        onTranslationModeChange={() => undefined}
        onStop={() => undefined}
      />,
    );
    expect(screen.queryByText("Asistente IA")).not.toBeInTheDocument();
  });

  it("shows a standalone error for a failed toggle (NO_INTERVIEWER_SEGMENT)", () => {
    render(
      <ActivePanel
        speaker="user"
        translationMode="latest"
        suggestion={null}
        suggestionStatus="idle"
        lastError="Todavía no hay intervención del entrevistador"
        segments={[]}
        onSpeakerChange={() => undefined}
        onTranslationModeChange={() => undefined}
        onStop={() => undefined}
      />,
    );
    expect(screen.getByRole("alert")).toHaveTextContent(
      "Todavía no hay intervención del entrevistador",
    );
  });
});
