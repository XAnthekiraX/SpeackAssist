import { describe, expect, it, vi } from "vitest";
import { fireEvent, render, screen } from "@testing-library/react";
import { TranslationModeToggle } from "./TranslationModeToggle";

describe("TranslationModeToggle", () => {
  it("renders both modes and marks the active one", () => {
    render(<TranslationModeToggle value="latest" onChange={() => undefined} />);
    expect(screen.getByRole("button", { name: "Solo última" })).toHaveAttribute(
      "aria-pressed",
      "true",
    );
    expect(screen.getByRole("button", { name: "Cada segmento" })).toHaveAttribute(
      "aria-pressed",
      "false",
    );
  });

  it("calls onChange with the new mode", () => {
    const onChange = vi.fn();
    render(<TranslationModeToggle value="latest" onChange={onChange} />);
    fireEvent.click(screen.getByRole("button", { name: "Cada segmento" }));
    expect(onChange).toHaveBeenCalledWith("all");
  });

  it("renders 'Cada segmento' before 'Solo última'", () => {
    render(<TranslationModeToggle value="all" onChange={() => undefined} />);
    const buttons = screen.getAllByRole("button");
    expect(buttons[0]).toHaveAccessibleName("Cada segmento");
    expect(buttons[1]).toHaveAccessibleName("Solo última");
  });
});
