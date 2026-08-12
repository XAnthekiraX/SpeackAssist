import { describe, expect, it } from "vitest";
import { render, screen } from "@testing-library/react";
import { ThinkingIndicator } from "./ThinkingIndicator";

describe("ThinkingIndicator", () => {
  it("announces the Spanish thinking text", () => {
    render(<ThinkingIndicator />);
    expect(screen.getByRole("status")).toHaveTextContent("Pensando…");
  });
});