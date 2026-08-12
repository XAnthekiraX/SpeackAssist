import { describe, expect, it, vi } from "vitest";
import { fireEvent, render, screen } from "@testing-library/react";
import { SpeakerToggle } from "./SpeakerToggle";

describe("SpeakerToggle", () => {
  it("renders both options and marks the active one", () => {
    render(<SpeakerToggle value="interviewer" onChange={() => undefined} />);
    const interviewer = screen.getByRole("button", { name: "Entrevistador" });
    const me = screen.getByRole("button", { name: "Yo" });
    expect(interviewer).toHaveAttribute("aria-pressed", "true");
    expect(me).toHaveAttribute("aria-pressed", "false");
  });

  it("calls onChange with the new speaker", () => {
    const onChange = vi.fn();
    render(<SpeakerToggle value="interviewer" onChange={onChange} />);
    fireEvent.click(screen.getByRole("button", { name: "Yo" }));
    expect(onChange).toHaveBeenCalledWith("user");
  });
});
