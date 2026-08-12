import { describe, expect, it, vi } from "vitest";
import { fireEvent, render, screen } from "@testing-library/react";
import { ActionRow } from "./ActionRow";

describe("ActionRow", () => {
  it("renders the export button while idle", () => {
    render(
      <ActionRow exportStatus="idle" onExport={() => undefined} onNewSession={() => undefined} />
    );
    expect(screen.getByRole("button", { name: "Exportar" })).toBeInTheDocument();
  });

  it("switches to exported when done", () => {
    render(
      <ActionRow exportStatus="done" onExport={() => undefined} onNewSession={() => undefined} />
    );
    expect(screen.getByRole("button", { name: "Exportado" })).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Exportar" })).not.toBeInTheDocument();
  });

  it("fires export and new-session actions", () => {
    const onExport = vi.fn();
    const onNewSession = vi.fn();
    render(<ActionRow exportStatus="idle" onExport={onExport} onNewSession={onNewSession} />);
    fireEvent.click(screen.getByRole("button", { name: "Exportar" }));
    fireEvent.click(screen.getByRole("button", { name: "Nueva sesión" }));
    expect(onExport).toHaveBeenCalledTimes(1);
    expect(onNewSession).toHaveBeenCalledTimes(1);
  });
});