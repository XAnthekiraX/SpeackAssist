import { describe, expect, it, vi } from "vitest";
import { fireEvent, render, screen } from "@testing-library/react";
import { CloseButton } from "./CloseButton";

describe("CloseButton", () => {
  it("renders the close label", () => {
    render(<CloseButton onClick={() => undefined} />);
    expect(screen.getByRole("button")).toHaveAccessibleName("Cerrar");
  });

  it("fires onClick", () => {
    const onClick = vi.fn();
    render(<CloseButton onClick={onClick} />);
    fireEvent.click(screen.getByRole("button"));
    expect(onClick).toHaveBeenCalledTimes(1);
  });
});