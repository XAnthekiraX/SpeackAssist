import { describe, expect, it } from "vitest";
import { render, screen } from "@testing-library/react";
import { StatusDot } from "./StatusDot";

describe("StatusDot", () => {
  it("labels the active state", () => {
    render(<StatusDot active />);
    expect(screen.getByTestId("status-dot")).toHaveAccessibleName("Sesión activa");
  });

  it("labels the inactive state", () => {
    render(<StatusDot active={false} />);
    expect(screen.getByTestId("status-dot")).toHaveAccessibleName("Sin sesión activa");
  });
});