import { describe, expect, it, vi } from "vitest";
import { fireEvent, render, screen } from "@testing-library/react";
import { ResizeGrip } from "./ResizeGrip";

function renderGrip(onResize = vi.fn()) {
  render(
    <ResizeGrip
      size={{ width: 380, height: 600 }}
      min={{ width: 280, height: 160 }}
      max={{ width: 1920, height: 1080 }}
      onResize={onResize}
    />,
  );
  return { grip: screen.getByTestId("resize-grip"), onResize };
}

describe("ResizeGrip", () => {
  it("grows the surface with the pointer delta", () => {
    const { grip, onResize } = renderGrip();

    fireEvent.mouseDown(grip, { button: 0, clientX: 100, clientY: 100 });
    fireEvent.mouseMove(grip, { clientX: 150, clientY: 120 });

    expect(onResize).toHaveBeenCalledWith({ width: 430, height: 620 });
  });

  it("respects the minimum size", () => {
    const { grip, onResize } = renderGrip();

    fireEvent.mouseDown(grip, { button: 0, clientX: 100, clientY: 100 });
    fireEvent.mouseMove(grip, { clientX: -900, clientY: -900 });

    expect(onResize).toHaveBeenLastCalledWith({ width: 280, height: 160 });
  });

  it("respects the monitor bounds", () => {
    const { grip, onResize } = renderGrip();

    fireEvent.mouseDown(grip, { button: 0, clientX: 0, clientY: 0 });
    fireEvent.mouseMove(grip, { clientX: 5000, clientY: 5000 });

    expect(onResize).toHaveBeenLastCalledWith({ width: 1920, height: 1080 });
  });

  it("stops resizing after the pointer is released", () => {
    const { grip, onResize } = renderGrip();

    fireEvent.mouseDown(grip, { button: 0, clientX: 100, clientY: 100 });
    fireEvent.mouseUp(grip);
    fireEvent.mouseMove(grip, { clientX: 300, clientY: 300 });

    expect(onResize).not.toHaveBeenCalled();
  });

  it("ignores buttons other than the primary one", () => {
    const { grip, onResize } = renderGrip();

    fireEvent.mouseDown(grip, { button: 2, clientX: 100, clientY: 100 });
    fireEvent.mouseMove(grip, { clientX: 300, clientY: 300 });

    expect(onResize).not.toHaveBeenCalled();
  });
});
