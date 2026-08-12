import { describe, expect, it, vi } from "vitest";
import { fireEvent, render, screen } from "@testing-library/react";
import { ContextEditor } from "./ContextEditor";

describe("ContextEditor", () => {
  it("renders the label, counter and shows errors", () => {
    render(
      <ContextEditor value="hola" onChange={() => undefined} error="El contexto es obligatorio" />,
    );
    expect(screen.getByLabelText("Contexto pre-sesión")).toBeInTheDocument();
    expect(screen.getByText("4 / 10000")).toBeInTheDocument();
    expect(screen.getByText("El contexto es obligatorio")).toBeInTheDocument();
  });

  it("fires change and blur callbacks", () => {
    const onChange = vi.fn();
    const onBlur = vi.fn();
    render(<ContextEditor value="" onChange={onChange} onBlur={onBlur} />);
    const textarea = screen.getByLabelText("Contexto pre-sesión");
    fireEvent.change(textarea, { target: { value: "texto" } });
    fireEvent.blur(textarea);
    expect(onChange).toHaveBeenCalledWith("texto");
    expect(onBlur).toHaveBeenCalled();
  });
});