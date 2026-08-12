import { describe, expect, it } from "vitest";
import { render, screen } from "@testing-library/react";
import { AssistantBubble } from "./AssistantBubble";

const PROPS = {
  answer: "I have five years of experience with Node.js.",
  translatedAnswer: "Tengo cinco años de experiencia con Node.js.",
  lastError: null,
};

describe("AssistantBubble", () => {
  it("renders the suggested answer and its Spanish translation", () => {
    render(<AssistantBubble {...PROPS} suggestionStatus="ready" />);
    expect(screen.getByText("Asistente IA")).toBeInTheDocument();
    expect(screen.getByText("I have five years of experience with Node.js.")).toBeInTheDocument();
    expect(screen.getByText("Tengo cinco años de experiencia con Node.js.")).toBeInTheDocument();
  });

  it("shows the thinking indicator while generating", () => {
    render(<AssistantBubble {...PROPS} suggestionStatus="thinking" />);
    expect(screen.getByTestId("thinking-indicator")).toBeInTheDocument();
  });

  it("shows the error notice on failure", () => {
    render(
      <AssistantBubble
        {...PROPS}
        suggestionStatus="failed"
        lastError="No se pudo conectar con el servicio local"
      />,
    );
    expect(screen.getByTestId("error-notice")).toHaveTextContent(
      "No se pudo conectar con el servicio local",
    );
  });

  it("renders nothing visible in the idle state", () => {
    render(<AssistantBubble {...PROPS} suggestionStatus="idle" />);
    expect(screen.queryByText("I have five years of experience with Node.js.")).not.toBeInTheDocument();
  });
});
