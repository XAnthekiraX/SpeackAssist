import { describe, expect, it, vi } from "vitest";
import { fireEvent, render, screen } from "@testing-library/react";
import { FloatingChip } from "./FloatingChip";

function noop(): void {
  /* noop */
}

describe("FloatingChip", () => {
  it("renders the show-panel label and an active status dot", () => {
    render(<FloatingChip sessionActive onClick={noop} onMouseDown={noop} />);
    expect(screen.getByRole("button")).toHaveAccessibleName("Mostrar panel");
    expect(screen.getByTestId("status-dot")).toHaveAccessibleName("Sesión activa");
  });

  it("renders an inactive status dot when no session is active", () => {
    render(<FloatingChip sessionActive={false} onClick={noop} onMouseDown={noop} />);
    expect(screen.getByTestId("status-dot")).toHaveAccessibleName("Sin sesión activa");
  });

  it("fires onClick", () => {
    const onClick = vi.fn();
    render(<FloatingChip sessionActive={false} onClick={onClick} onMouseDown={noop} />);
    fireEvent.click(screen.getByRole("button"));
    expect(onClick).toHaveBeenCalledTimes(1);
  });

  it("forwards the mouse handler used for dragging", () => {
    const onMouseDown = vi.fn();
    render(<FloatingChip sessionActive={false} onClick={noop} onMouseDown={onMouseDown} />);
    fireEvent.mouseDown(screen.getByRole("button"), { button: 0 });
    expect(onMouseDown).toHaveBeenCalledTimes(1);
  });
});
