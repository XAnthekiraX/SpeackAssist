import { describe, expect, it, vi } from "vitest";
import { fireEvent, render, screen } from "@testing-library/react";
import { LanguageLevelSelect } from "./LanguageLevelSelect";

describe("LanguageLevelSelect", () => {
  const onChange = vi.fn();

  it("shows the six CEFR levels plus the no-level placeholder", () => {
    render(<LanguageLevelSelect value={null} onChange={onChange} />);
    const select = screen.getByLabelText("Nivel de respuesta") as HTMLSelectElement;
    expect(select.value).toBe("");
    const optionLabels = Array.from(select.options).map((option) => option.label);
    expect(optionLabels).toEqual([
      "Sin nivel",
      "A1",
      "A2",
      "B1",
      "B2",
      "C1",
      "C2",
    ]);
  });

  it("shows the hint about suggested answers", () => {
    render(<LanguageLevelSelect value="b1" onChange={onChange} />);
    expect(
      screen.getByText("Las respuestas sugeridas se redactarán en este nivel de idioma"),
    ).toBeInTheDocument();
  });

  it("reports the selected level", () => {
    render(<LanguageLevelSelect value={null} onChange={onChange} />);
    fireEvent.change(screen.getByLabelText("Nivel de respuesta"), {
      target: { value: "b1" },
    });
    expect(onChange).toHaveBeenCalledWith("b1");
  });

  it("reports null when the placeholder is selected again", () => {
    render(<LanguageLevelSelect value="c1" onChange={onChange} />);
    fireEvent.change(screen.getByLabelText("Nivel de respuesta"), {
      target: { value: "" },
    });
    expect(onChange).toHaveBeenCalledWith(null);
  });
});
