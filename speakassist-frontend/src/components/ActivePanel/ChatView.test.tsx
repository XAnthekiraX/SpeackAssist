import { describe, expect, it } from "vitest";
import { render, screen } from "@testing-library/react";
import type { TranscriptSegment } from "../../domain/types";
import { ChatView } from "./ChatView";

function segment(overrides: Partial<TranscriptSegment>): TranscriptSegment {
  return {
    segmentId: "1",
    text: "Hello",
    language: "en",
    speaker: "interviewer",
    startTime: 0,
    endTime: 1,
    translatedText: null,
    ...overrides,
  };
}

describe("ChatView", () => {
  it("shows the empty state when there are no segments", () => {
    render(<ChatView segments={[]} />);
    expect(screen.getByText("No hay transcripción todavía")).toBeInTheDocument();
  });

  it("groups consecutive segments of the same speaker into one bubble", () => {
    render(
      <ChatView
        segments={[
          segment({ segmentId: "1", text: "Tell me", startTime: 0, turn: 0 }),
          segment({ segmentId: "2", text: "about yourself", startTime: 2, turn: 0 }),
          segment({ segmentId: "3", text: "I am a developer", speaker: "user", startTime: 4, turn: 1 }),
        ]}
      />,
    );
    // The first two interviewer segments share a bubble.
    expect(screen.getByText("Tell me about yourself")).toBeInTheDocument();
    expect(screen.getByText("I am a developer")).toBeInTheDocument();
  });

  it("starts a new bubble when the speaker toggles back, even without a segment in between", () => {
    render(
      <ChatView
        segments={[
          // Interviewer turn 0: question. Then the user toggles to "Yo" (no
          // transcript) and back to interviewer (turn 2). The new interviewer
          // transcription must NOT be merged into the previous bubble.
          segment({ segmentId: "1", text: "First question", turn: 0 }),
          segment({ segmentId: "2", text: "Second question", turn: 2 }),
        ]}
      />,
    );
    expect(screen.getByText("First question")).toBeInTheDocument();
    expect(screen.getByText("Second question")).toBeInTheDocument();
    expect(screen.queryByText("First question Second question")).not.toBeInTheDocument();
    expect(screen.getAllByText("Entrevistador")).toHaveLength(2);
  });

  it("shows the translation below the transcription", () => {
    render(
      <ChatView
        segments={[
          segment({ text: "Tell me about yourself", translatedText: "Cuéntame sobre ti" }),
        ]}
      />,
    );
    expect(screen.getByText("Tell me about yourself")).toBeInTheDocument();
    expect(screen.getByText("Cuéntame sobre ti")).toBeInTheDocument();
  });

  it("starts a new bubble when a long pause separates same-speaker segments", () => {
    render(
      <ChatView
        segments={[
          segment({ segmentId: "1", text: "First utterance", startTime: 0, endTime: 1, turn: 0 }),
          segment({ segmentId: "2", text: "Second utterance", startTime: 4, endTime: 5, turn: 0 }),
        ]}
      />,
    );
    // Gap 4 - 1 = 3s > 1.5s: silence ends the bubble.
    expect(screen.getByText("First utterance")).toBeInTheDocument();
    expect(screen.getByText("Second utterance")).toBeInTheDocument();
    expect(screen.queryByText("First utterance Second utterance")).not.toBeInTheDocument();
  });

  it("shows translations only on the last bubble in latest mode", () => {
    render(
      <ChatView
        translationMode="latest"
        segments={[
          segment({ segmentId: "1", text: "Question", translatedText: "Pregunta", turn: 0 }),
          segment({ segmentId: "2", text: "Answer", speaker: "user", translatedText: "Respuesta", turn: 1 }),
        ]}
      />,
    );
    expect(screen.getByText("Question")).toBeInTheDocument();
    expect(screen.queryByText("Pregunta")).not.toBeInTheDocument();
    expect(screen.getByText("Respuesta")).toBeInTheDocument();
  });

  it("shows translations on every bubble in all mode", () => {
    render(
      <ChatView
        translationMode="all"
        segments={[
          segment({ segmentId: "1", text: "Question", translatedText: "Pregunta", turn: 0 }),
          segment({ segmentId: "2", text: "Answer", speaker: "user", translatedText: "Respuesta", turn: 1 }),
        ]}
      />,
    );
    expect(screen.getByText("Pregunta")).toBeInTheDocument();
    expect(screen.getByText("Respuesta")).toBeInTheDocument();
  });

  it("labels bubbles by speaker name", () => {
    render(
      <ChatView
        segments={[
          segment({ speaker: "interviewer" }),
          segment({ speaker: "user", text: "Hello user", segmentId: "9" }),
        ]}
      />,
    );
    expect(screen.getAllByText("Entrevistador").length).toBeGreaterThan(0);
    expect(screen.getByText("Yo")).toBeInTheDocument();
  });
});
