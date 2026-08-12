import { describe, expect, it, vi } from "vitest";
import { fireEvent, render, screen } from "@testing-library/react";
import type { ModelInfo } from "../../domain/types";
import { ModelSelect } from "./ModelSelect";

const models: ModelInfo[] = [
  { name: "qwen2.5:7b", sizeBytes: 4683679132, family: "qwen2", modifiedAt: "t" },
  { name: "llama3.1:8b", sizeBytes: 4663123456, family: "llama", modifiedAt: "t" },
];

const onChange = vi.fn();

describe("ModelSelect", () => {
  it("shows the loading state", () => {
    render(<ModelSelect models={null} loading error={false} value={null} onChange={onChange} />);
    expect(screen.getByText("Cargando modelos…")).toBeInTheDocument();
  });

  it("shows the error state", () => {
    render(<ModelSelect models={null} loading={false} error value={null} onChange={onChange} />);
    expect(screen.getByRole("alert")).toHaveTextContent("No se pudieron cargar los modelos");
    expect(screen.queryByRole("combobox")).not.toBeInTheDocument();
  });

  it("shows an empty, disabled select when there are no models", () => {
    render(<ModelSelect models={[]} loading={false} error={false} value={null} onChange={onChange} />);
    const select = screen.getByLabelText("Modelo de IA") as HTMLSelectElement;
    expect(select).toBeDisabled();
    expect(screen.getByText("No hay modelos disponibles")).toBeInTheDocument();
  });

  it("renders model options with their size in MB", () => {
    render(<ModelSelect models={models} loading={false} error={false} value={null} onChange={onChange} />);
    const select = screen.getByLabelText("Modelo de IA");
    expect(screen.getByText(/qwen2\.5:7b/)).toHaveTextContent("4466.7 MB");
    fireEvent.change(select, { target: { value: "llama3.1:8b" } });
    expect(onChange).toHaveBeenCalledWith("llama3.1:8b");
  });
});