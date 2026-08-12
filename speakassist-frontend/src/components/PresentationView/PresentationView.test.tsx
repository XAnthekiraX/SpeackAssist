import { describe, expect, it, vi } from "vitest";
import { fireEvent, render, screen } from "@testing-library/react";
import { PresentationView } from "./PresentationView";
import { defaultLocale, getT } from "../../i18n";

describe("PresentationView", () => {
  it("renders the logo and the start call-to-action", () => {
    render(<PresentationView onStart={() => undefined} />);
    expect(screen.getByAltText(getT(defaultLocale, "presentation.logoAlt"))).toBeInTheDocument();
    expect(screen.getByText(getT(defaultLocale, "presentation.tagline"))).toBeInTheDocument();
    expect(screen.getByRole("button", { name: getT(defaultLocale, "presentation.start") })).toBeInTheDocument();
  });

  it("triggers onStart when the start button is clicked", () => {
    const onStart = vi.fn();
    render(<PresentationView onStart={onStart} />);
    fireEvent.click(screen.getByRole("button", { name: getT(defaultLocale, "presentation.start") }));
    expect(onStart).toHaveBeenCalledTimes(1);
  });
});