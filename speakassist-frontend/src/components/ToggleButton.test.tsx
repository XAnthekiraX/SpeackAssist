import { describe, expect, it, vi } from "vitest";
import { fireEvent, render, screen } from "@testing-library/react";
import { ToggleButton } from "./ToggleButton";

describe("ToggleButton", () => {
  it("renders the hide label while visible", () => {
    render(<ToggleButton visible onClick={() => undefined} />);
    expect(screen.getByRole("button")).toHaveAccessibleName("Ocultar panel");
  });

  it("renders the show label while hidden", () => {
    render(<ToggleButton visible={false} onClick={() => undefined} />);
    expect(screen.getByRole("button")).toHaveAccessibleName("Mostrar panel");
  });

  it("fires onClick", () => {
    const onClick = vi.fn();
    render(<ToggleButton visible onClick={onClick} />);
    fireEvent.click(screen.getByRole("button"));
    expect(onClick).toHaveBeenCalledTimes(1);
  });
});