import { describe, expect, it } from "vitest";
import { render, screen } from "@testing-library/react";
import { ErrorNotice } from "./ErrorNotice";

describe("ErrorNotice", () => {
  it("renders the given message as an alert", () => {
    render(<ErrorNotice message="No se pudo conectar con el servicio local" />);
    const alert = screen.getByRole("alert");
    expect(alert).toHaveTextContent("No se pudo conectar con el servicio local");
  });
});