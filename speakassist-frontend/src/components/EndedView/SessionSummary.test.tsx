import { describe, expect, it } from "vitest";
import { render, screen } from "@testing-library/react";
import { SessionSummary } from "./SessionSummary";

describe("SessionSummary", () => {
  it("renders the summary rows", () => {
    render(
      <SessionSummary
        summary={{ questionCount: 3, segmentCount: 42, language: "es", model: "qwen" }}
      />
    );
    expect(screen.getByText("Preguntas")).toBeInTheDocument();
    expect(screen.getByText("3")).toBeInTheDocument();
    expect(screen.getByText("Segmentos")).toBeInTheDocument();
    expect(screen.getByText("42")).toBeInTheDocument();
    expect(screen.getByText("Idioma")).toBeInTheDocument();
    expect(screen.getByText("es")).toBeInTheDocument();
    expect(screen.getByText("Modelo")).toBeInTheDocument();
    expect(screen.getByText("qwen")).toBeInTheDocument();
  });

  it("shows a dash when the language is empty", () => {
    render(
      <SessionSummary summary={{ questionCount: 0, segmentCount: 0, language: "", model: "m" }} />
    );
    expect(screen.getByText("—")).toBeInTheDocument();
  });
});