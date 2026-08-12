import { describe, expect, it, vi } from "vitest";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { HttpRequestError } from "../../api/client";
import type { ModelInfo } from "../../domain/types";
import { IdleForm, type StartValues } from "./IdleForm";

const models: ModelInfo[] = [
  { name: "qwen2.5:7b", sizeBytes: 1000, family: "qwen2", modifiedAt: "t" },
];

describe("IdleForm", () => {
  const onStart = vi.fn<(values: StartValues) => Promise<void>>();
  const onHotkeyChange = vi.fn();

  function renderForm() {
    return render(
      <IdleForm
        models={models}
        modelsError={false}
        hotkey="Ctrl+Alt+S"
        onHotkeyChange={onHotkeyChange}
        onStart={onStart}
      />,
    );
  }

  function enableContext() {
    fireEvent.click(screen.getByLabelText("Añadir contexto"));
  }

  function selectModel() {
    fireEvent.change(screen.getByLabelText("Modelo de IA"), {
      target: { value: "qwen2.5:7b" },
    });
  }

  function fillValidForm() {
    enableContext();
    fireEvent.change(screen.getByLabelText("Contexto pre-sesión"), {
      target: { value: "Soy una persona organizada." },
    });
    selectModel();
  }

  beforeEach(() => {
    onStart.mockReset();
    onHotkeyChange.mockReset();
    onStart.mockResolvedValue(undefined);
  });

  it("starts with the context toggle off and the editor hidden", () => {
    renderForm();
    expect(screen.queryByLabelText("Contexto pre-sesión")).not.toBeInTheDocument();
    expect(screen.queryByLabelText("Nivel de respuesta")).not.toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Iniciar sesión" })).toBeDisabled();
  });

  it("shows the answer level selector first when the context toggle is enabled", () => {
    renderForm();
    enableContext();
    const level = screen.getByLabelText("Nivel de respuesta");
    const editor = screen.getByLabelText("Contexto pre-sesión");
    expect(level).toBeInTheDocument();
    expect(editor).toBeInTheDocument();
    // The level selector comes before the context textarea in the DOM.
    expect(level.compareDocumentPosition(editor) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
  });

  it("enables start with only the model when context is off", () => {
    renderForm();
    const start = screen.getByRole("button", { name: "Iniciar sesión" });
    expect(start).toBeDisabled();
    selectModel();
    expect(start).toBeEnabled();
  });

  it("requires context when the toggle is enabled", () => {
    renderForm();
    enableContext();
    selectModel();
    const start = screen.getByRole("button", { name: "Iniciar sesión" });
    expect(start).toBeDisabled();

    fireEvent.change(screen.getByLabelText("Contexto pre-sesión"), {
      target: { value: "contexto" },
    });
    expect(start).toBeEnabled();
  });

  it("validates the context on blur when the toggle is enabled", () => {
    renderForm();
    enableContext();
    fireEvent.blur(screen.getByLabelText("Contexto pre-sesión"));
    expect(screen.getByText("El contexto es obligatorio")).toBeInTheDocument();
  });

  it("does not resurface a stale context error when the toggle is re-enabled", () => {
    renderForm();
    // Toggle on, blur -> "required" error.
    enableContext();
    fireEvent.blur(screen.getByLabelText("Contexto pre-sesión"));
    expect(screen.getByText("El contexto es obligatorio")).toBeInTheDocument();

    // Toggle off hides the editor and the error.
    fireEvent.click(screen.getByLabelText("Añadir contexto"));
    expect(screen.queryByText("El contexto es obligatorio")).not.toBeInTheDocument();

    // Re-enabling must not show the stale error until the user interacts again.
    fireEvent.click(screen.getByLabelText("Añadir contexto"));
    expect(screen.queryByText("El contexto es obligatorio")).not.toBeInTheDocument();
  });

  it("submits an empty context when the toggle is off", async () => {
    renderForm();
    selectModel();
    fireEvent.click(screen.getByRole("button", { name: "Iniciar sesión" }));
    await waitFor(() => expect(onStart).toHaveBeenCalledTimes(1));
    expect(onStart.mock.calls[0][0]).toEqual({
      context: "",
      language: "auto",
      model: "qwen2.5:7b",
      answerLevel: null,
    });
  });

  it("submits the trimmed values with the toggle on", async () => {
    renderForm();
    fillValidForm();
    fireEvent.click(screen.getByRole("button", { name: "Iniciar sesión" }));
    await waitFor(() => expect(onStart).toHaveBeenCalledTimes(1));
    const values: StartValues = onStart.mock.calls[0][0];
    expect(values).toEqual({
      context: "Soy una persona organizada.",
      language: "auto",
      model: "qwen2.5:7b",
      answerLevel: null,
    });
  });

  it("submits the selected answer level with the toggle on", async () => {
    renderForm();
    fillValidForm();
    fireEvent.change(screen.getByLabelText("Nivel de respuesta"), {
      target: { value: "b2" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Iniciar sesión" }));
    await waitFor(() => expect(onStart).toHaveBeenCalledTimes(1));
    const values: StartValues = onStart.mock.calls[0][0];
    expect(values.answerLevel).toBe("b2");
  });

  it("submits no level when the toggle is off even if one was selected before", async () => {
    renderForm();
    enableContext();
    fireEvent.change(screen.getByLabelText("Nivel de respuesta"), {
      target: { value: "c1" },
    });
    fireEvent.click(screen.getByLabelText("Añadir contexto")); // toggle off
    selectModel();
    fireEvent.click(screen.getByRole("button", { name: "Iniciar sesión" }));
    await waitFor(() => expect(onStart).toHaveBeenCalledTimes(1));
    expect(onStart.mock.calls[0][0].answerLevel).toBeNull();
  });

  it("shows the active-session warning on SESSION_ALREADY_ACTIVE", async () => {
    onStart.mockRejectedValue(
      new HttpRequestError({
        code: "SESSION_ALREADY_ACTIVE",
        message: "busy",
        details: {},
      }),
    );
    renderForm();
    fillValidForm();
    fireEvent.click(screen.getByRole("button", { name: "Iniciar sesión" }));
    await waitFor(() =>
      expect(screen.getByRole("alert")).toHaveTextContent(
        "Ya hay una sesión activa en el servicio local",
      ),
    );
  });

  it("shows the connection error on unexpected failures", async () => {
    onStart.mockRejectedValue(new Error("boom"));
    renderForm();
    fillValidForm();
    fireEvent.click(screen.getByRole("button", { name: "Iniciar sesión" }));
    await waitFor(() =>
      expect(screen.getByRole("alert")).toHaveTextContent(
        "No se pudo conectar con el servicio local",
      ),
    );
  });

  it("validates the model on submit while the button stays disabled", () => {
    const { container } = renderForm();
    fireEvent.submit(container.querySelector("form") as HTMLFormElement);
    expect(screen.getByRole("alert")).toHaveTextContent("Selecciona un modelo");
    expect(screen.getByRole("button", { name: "Iniciar sesión" })).toBeDisabled();
  });
});
