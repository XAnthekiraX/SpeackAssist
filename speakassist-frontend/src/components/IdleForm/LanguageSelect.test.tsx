import { describe, expect, it, vi } from "vitest";
import { fireEvent, render, screen } from "@testing-library/react";
import { LanguageSelect } from "./LanguageSelect";

describe("LanguageSelect", () => {
  const onChange = vi.fn();

  it("defaults to auto with the three documented options", () => {
    render(<LanguageSelect value="auto" onChange={onChange} />);
    const select = screen.getByLabelText("Traducción") as HTMLSelectElement;
    expect(select.value).toBe("auto");
    const optionLabels = Array.from(select.options).map((option) => option.label);
    expect(optionLabels).toEqual([
      "Auto (detectar)",
      "Inglés (en)",
      "Portugués (pt)",
    ]);
  });

  it("shows the translation direction from and to", () => {
    render(<LanguageSelect value="en" onChange={onChange} />);
    expect(screen.getByText("De")).toBeInTheDocument();
    expect(screen.getByText("A: Español")).toBeInTheDocument();
  });

  it("reports language changes", () => {
    render(<LanguageSelect value="auto" onChange={onChange} />);
    fireEvent.change(screen.getByLabelText("Traducción"), {
      target: { value: "en" },
    });
    expect(onChange).toHaveBeenCalledWith("en");
  });

  it("shows the error message", () => {
    render(<LanguageSelect value="auto" onChange={onChange} error="Idioma no válido" />);
    expect(screen.getByText("Idioma no válido")).toBeInTheDocument();
  });
});
