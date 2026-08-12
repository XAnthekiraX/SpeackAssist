import { describe, expect, it, vi } from "vitest";
import { fireEvent, render, screen } from "@testing-library/react";
import { HotkeySettings } from "./HotkeySettings";

describe("HotkeySettings", () => {
  it("opens the popover and captures a valid combination", () => {
    const onChange = vi.fn();
    render(<HotkeySettings hotkey="Ctrl+Alt+S" onChange={onChange} />);

    fireEvent.click(screen.getByRole("button", { name: "Configurar" }));
    expect(screen.getByRole("dialog")).toBeInTheDocument();

    fireEvent.keyDown(window, { ctrlKey: true, altKey: true, key: "K" });
    expect(screen.getByText("Ctrl+Alt+K")).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "Aceptar" }));
    expect(onChange).toHaveBeenCalledWith("Ctrl+Alt+K");
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
  });

  it("rejects a combination without modifiers", () => {
    render(<HotkeySettings hotkey="Ctrl+Alt+S" onChange={() => undefined} />);
    fireEvent.click(screen.getByRole("button", { name: "Configurar" }));

    fireEvent.keyDown(window, { ctrlKey: false, altKey: false, key: "A" });
    expect(screen.getByRole("alert")).toHaveTextContent(
      "El atajo debe incluir Ctrl, Alt o Shift",
    );
  });

  it("closes on Escape without applying changes", () => {
    const onChange = vi.fn();
    render(<HotkeySettings hotkey="Ctrl+Alt+S" onChange={onChange} />);
    fireEvent.click(screen.getByRole("button", { name: "Configurar" }));

    fireEvent.keyDown(window, { ctrlKey: true, key: "K" });
    fireEvent.keyDown(window, { key: "Escape" });
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
    expect(onChange).not.toHaveBeenCalled();
  });

  it("cancels without applying changes", () => {
    const onChange = vi.fn();
    render(<HotkeySettings hotkey="Ctrl+Alt+S" onChange={onChange} />);
    fireEvent.click(screen.getByRole("button", { name: "Configurar" }));
    fireEvent.keyDown(window, { ctrlKey: true, altKey: true, key: "K" });

    fireEvent.click(screen.getByRole("button", { name: "Cancelar" }));
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
    expect(onChange).not.toHaveBeenCalled();
  });
});