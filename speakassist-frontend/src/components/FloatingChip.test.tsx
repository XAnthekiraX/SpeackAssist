import { describe, expect, it, vi } from "vitest";
import { fireEvent, render, screen } from "@testing-library/react";
import { FloatingChip } from "./FloatingChip";

function noop(): void {
  /* noop */
}

describe("FloatingChip", () => {
  it("renders the show-panel label and an active status dot", () => {
    render(
      <FloatingChip
        sessionActive
        onClick={noop}
        onMouseDown={noop}
        onMouseMove={noop}
        onMouseUp={noop}
      />,
    );
    expect(screen.getByRole("button")).toHaveAccessibleName("Mostrar panel");
    expect(screen.getByTestId("status-dot")).toHaveAccessibleName("Sesión activa");
  });

  it("renders an inactive status dot when no session is active", () => {
    render(
      <FloatingChip
        sessionActive={false}
        onClick={noop}
        onMouseDown={noop}
        onMouseMove={noop}
        onMouseUp={noop}
      />,
    );
    expect(screen.getByTestId("status-dot")).toHaveAccessibleName("Sin sesión activa");
  });

  it("fires onClick", () => {
    const onClick = vi.fn();
    render(
      <FloatingChip
        sessionActive={false}
        onClick={onClick}
        onMouseDown={noop}
        onMouseMove={noop}
        onMouseUp={noop}
      />,
    );
    fireEvent.click(screen.getByRole("button"));
    expect(onClick).toHaveBeenCalledTimes(1);
  });

  it("forwards the mouse handlers used for dragging", () => {
    const onMouseDown = vi.fn();
    const onMouseMove = vi.fn();
    const onMouseUp = vi.fn();
    render(
      <FloatingChip
        sessionActive={false}
        onClick={noop}
        onMouseDown={onMouseDown}
        onMouseMove={onMouseMove}
        onMouseUp={onMouseUp}
      />,
    );
    const button = screen.getByRole("button");
    fireEvent.mouseDown(button, { button: 0 });
    fireEvent.mouseMove(button);
    fireEvent.mouseUp(button);
    expect(onMouseDown).toHaveBeenCalledTimes(1);
    expect(onMouseMove).toHaveBeenCalledTimes(1);
    expect(onMouseUp).toHaveBeenCalledTimes(1);
  });
});