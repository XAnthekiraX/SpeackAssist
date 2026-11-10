import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import App from "./App";
import { LogicalPosition } from "@tauri-apps/api/dpi";
import { startAudioCapture, stopAudioCapture } from "./api/audioCapture";
import {
  createSession,
  exportSession,
  setSpeaker,
  setTranslationMode,
  stopSession,
} from "./api/sessions";
import { getModels } from "./api/models";
import { getConfig } from "./api/config";
import {
  installFakeWebSocket,
  latestSocket,
  restoreWebSocket,
} from "./test/fakeWebSocket";
import type { SessionStatusResponse } from "./domain/types";

const invokeMock = vi.hoisted(() => vi.fn());
const currentMonitorMock = vi.hoisted(() => vi.fn());
const getCurrentWindowMock = vi.hoisted(() => vi.fn());

vi.mock("@tauri-apps/api/core", () => ({ invoke: invokeMock }));
vi.mock("@tauri-apps/api/dpi", () => ({
  LogicalPosition: class {},
  LogicalSize: class {},
}));
vi.mock("@tauri-apps/api/window", () => ({
  currentMonitor: currentMonitorMock,
  getCurrentWindow: getCurrentWindowMock,
}));
vi.mock("@tauri-apps/plugin-global-shortcut", () => ({
  register: vi.fn().mockResolvedValue(undefined),
  unregister: vi.fn().mockResolvedValue(undefined),
}));
vi.mock("./api/audioCapture", () => ({
  startAudioCapture: vi.fn(),
  stopAudioCapture: vi.fn(),
}));
vi.mock("./api/models", () => ({ getModels: vi.fn() }));
vi.mock("./api/sessions", () => ({
  createSession: vi.fn(),
  stopSession: vi.fn(),
  exportSession: vi.fn(),
  setSpeaker: vi.fn(),
  setTranslationMode: vi.fn(),
}));
vi.mock("./api/config", () => ({
  getConfig: vi.fn(),
}));

const mockedStartAudioCapture = vi.mocked(startAudioCapture);
const mockedStopAudioCapture = vi.mocked(stopAudioCapture);
const mockedGetModels = vi.mocked(getModels);
const mockedGetConfig = vi.mocked(getConfig);
const mockedCreateSession = vi.mocked(createSession);
const mockedStopSession = vi.mocked(stopSession);
const mockedExportSession = vi.mocked(exportSession);
const mockedSetSpeaker = vi.mocked(setSpeaker);
const mockedSetTranslationMode = vi.mocked(setTranslationMode);

function activeStatus(): SessionStatusResponse {
  return {
    sessionId: "s1",
    status: "active",
    startTime: "2026-08-10T18:30:00Z",
    endTime: null,
    language: "es",
    model: "qwen2.5:7b",
    questionCount: 0,
    segmentCount: 0,
  };
}

function endedStatus(): SessionStatusResponse {
  return {
    ...activeStatus(),
    status: "ended",
    endTime: "2026-08-10T18:35:00Z",
  };
}

describe("App integration", () => {
  /**
   * `overlay_supported` decides between the layer-shell surface (Wayland) and a
   * regular always-on-top window (X11). Every other command resolves to `true`.
   */
  function mockSurfaceMode(
    overlay: boolean,
    usable: { width: number; height: number } | null = null,
  ): void {
    invokeMock.mockImplementation(async (command: string) => {
      if (command === "overlay_supported") {
        return overlay;
      }
      if (command === "overlay_usable_area") {
        return usable;
      }
      return true;
    });
  }

  beforeEach(() => {
    localStorage.clear();
    installFakeWebSocket();
    invokeMock.mockReset();
    currentMonitorMock.mockReset();
    getCurrentWindowMock.mockReset();
    mockSurfaceMode(false);
    currentMonitorMock.mockResolvedValue({
      position: { x: 0, y: 0 },
      size: { width: 1920, height: 1080 },
      workArea: { position: { x: 0, y: 0 }, size: { width: 1920, height: 1080 } },
      scaleFactor: 1,
    });
    getCurrentWindowMock.mockReturnValue({
      setPosition: vi.fn().mockResolvedValue(undefined),
      setSize: vi.fn().mockResolvedValue(undefined),
      scaleFactor: vi.fn().mockResolvedValue(1),
      close: vi.fn().mockResolvedValue(undefined),
      onResized: vi.fn().mockResolvedValue(vi.fn()),
      startDragging: vi.fn().mockResolvedValue(undefined),
      innerPosition: vi.fn().mockResolvedValue({ x: 0, y: 0 }),
    });
    mockedStartAudioCapture.mockReset();
    mockedStopAudioCapture.mockReset();
    mockedStartAudioCapture.mockResolvedValue(undefined);
    mockedStopAudioCapture.mockResolvedValue(undefined);
    mockedGetModels.mockReset();
    mockedGetConfig.mockReset();
    mockedCreateSession.mockReset();
    mockedStopSession.mockReset();
    mockedExportSession.mockReset();
    mockedSetSpeaker.mockReset();
    mockedSetTranslationMode.mockReset();
    mockedSetSpeaker.mockResolvedValue(activeStatus());
    mockedSetTranslationMode.mockResolvedValue(activeStatus());
    mockedGetModels.mockResolvedValue([
      { name: "qwen2.5:7b", sizeBytes: 1000, family: "qwen2", modifiedAt: "t" },
    ]);
    mockedGetConfig.mockResolvedValue({
      allowedLanguages: ["en", "pt"],
      maxContextQuestions: 5,
    });
  });

  afterEach(() => {
    restoreWebSocket();
  });

  async function renderApp() {
    render(<App />);
    await waitFor(() => expect(screen.getByRole("button", { name: "Comenzar" })).toBeEnabled());
    fireEvent.click(screen.getByRole("button", { name: "Comenzar" }));
    await waitFor(() => expect(screen.getByLabelText("Modelo de IA")).toBeEnabled());
  }

  async function startSession() {
    await renderApp();
    fireEvent.click(screen.getByLabelText("Añadir contexto"));
    fireEvent.change(screen.getByLabelText("Contexto pre-sesión"), {
      target: { value: "Soy una persona organizada." },
    });
    fireEvent.change(screen.getByLabelText("Modelo de IA"), { target: { value: "qwen2.5:7b" } });
    mockedCreateSession.mockResolvedValue(activeStatus());
    fireEvent.click(screen.getByRole("button", { name: "Iniciar sesión" }));
    await waitFor(() => expect(screen.getByText("Transcripción")).toBeInTheDocument());
    await waitFor(() => expect(latestSocket()).toBeDefined());
    act(() => latestSocket()?.openFromServer());
  }

  it("starts a session, launches the audio capturer and renders the Active state", async () => {
    await startSession();
    expect(mockedCreateSession).toHaveBeenCalledTimes(1);
    expect(mockedCreateSession).toHaveBeenCalledWith({
      preSessionContext: "Soy una persona organizada.",
      language: "auto",
      model: "qwen2.5:7b",
      answerLevel: null,
    });
    expect(mockedStartAudioCapture).toHaveBeenCalledWith("s1");
    expect(screen.getByRole("button", { name: "Detener" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Entrevistador" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Yo" })).toBeInTheDocument();
    expect(screen.getByText(/Sesión s1/)).toBeInTheDocument();
  });

  it("starts a session without context when the toggle is off", async () => {
    await renderApp();
    fireEvent.change(screen.getByLabelText("Modelo de IA"), { target: { value: "qwen2.5:7b" } });
    mockedCreateSession.mockResolvedValue(activeStatus());
    fireEvent.click(screen.getByRole("button", { name: "Iniciar sesión" }));
    await waitFor(() => expect(screen.getByText("Transcripción")).toBeInTheDocument());
    expect(mockedCreateSession).toHaveBeenCalledWith({
      preSessionContext: "",
      language: "auto",
      model: "qwen2.5:7b",
      answerLevel: null,
    });
  });

  it("renders the transcript as chat bubbles and the assistant suggestion", async () => {
    await startSession();
    act(() => {
      latestSocket()?.emitJson({
        event: "transcript_segment",
        session_id: "s1",
        segment_id: "1",
        text: "Your experience?",
        language: "en",
        speaker: "interviewer",
        start_time: 1.0,
        end_time: 2.0,
      });
      latestSocket()?.emitJson({
        event: "segment_translated",
        session_id: "s1",
        segment_id: "1",
        translated_text: "¿Tu experiencia?",
      });
      latestSocket()?.emitJson({
        event: "question_detected",
        session_id: "s1",
        question_id: "q1",
        text: "Your experience?",
        language: "en",
      });
      latestSocket()?.emitJson({
        event: "suggestion_ready",
        session_id: "s1",
        question_id: "q1",
        translated_text: "¿Cuál es tu experiencia?",
        answer: "I am resilient and proactive.",
        translated_answer: "Soy resiliente y proactivo.",
      });
    });
    // The interviewer bubble shows the transcription and the live translation.
    expect(screen.getByText("Your experience?")).toBeInTheDocument();
    expect(screen.getByText("¿Tu experiencia?")).toBeInTheDocument();
    // The assistant bubble shows the suggested answer and its translation.
    expect(screen.getByText("Asistente IA")).toBeInTheDocument();
    expect(screen.getByText("I am resilient and proactive.")).toBeInTheDocument();
    expect(screen.getByText("Soy resiliente y proactivo.")).toBeInTheDocument();
  });

  it("toggles the speaker to Yo and requests suggestions from the backend", async () => {
    await startSession();
    fireEvent.click(screen.getByRole("button", { name: "Yo" }));
    expect(mockedSetSpeaker).toHaveBeenCalledWith("s1", "user");
    expect(screen.getByRole("button", { name: "Yo" })).toHaveAttribute("aria-pressed", "true");
  });

  it("switches the translation mode via the backend", async () => {
    await startSession();
    fireEvent.click(screen.getByRole("button", { name: "Cada segmento" }));
    expect(mockedSetTranslationMode).toHaveBeenCalledWith("s1", "all");
    expect(screen.getByRole("button", { name: "Cada segmento" })).toHaveAttribute("aria-pressed", "true");
  });

  it("renders the error notice and keeps the session active on suggestion_failed", async () => {
    await startSession();
    act(() => {
      latestSocket()?.emitJson({
        event: "suggestion_failed",
        session_id: "s1",
        question_id: "q1",
        error_code: "OLLAMA_UNREACHABLE",
        message: "No se pudo conectar con el servicio local",
      });
    });
    expect(screen.getByRole("alert")).toHaveTextContent(
      "No se pudo conectar con el servicio local",
    );
    expect(screen.getByRole("button", { name: "Detener" })).toBeInTheDocument();
  });

  it("stops and exports the session", async () => {
    await startSession();
    mockedStopSession.mockResolvedValue(endedStatus());
    mockedExportSession.mockResolvedValue({ exportPath: "/app/exports/x.md", fileName: "x.md" });

    fireEvent.click(screen.getByRole("button", { name: "Detener" }));
    await waitFor(() => expect(screen.getByText("Resumen")).toBeInTheDocument());
    expect(mockedStopAudioCapture).toHaveBeenCalled();
    expect(screen.getByRole("button", { name: "Nueva sesión" })).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "Exportar" }));
    await waitFor(() =>
      expect(screen.getByRole("button", { name: "Exportado" })).toBeInTheDocument(),
    );
    expect(mockedExportSession).toHaveBeenCalledWith("s1");
  });

  it("toggles between the panel and the floating chip", async () => {
    await renderApp();
    expect(screen.getAllByRole("button", { name: "Ocultar panel" }).length).toBeGreaterThan(0);

    fireEvent.click(screen.getAllByRole("button", { name: "Ocultar panel" })[0]);
    const chip = await screen.findByRole("button", { name: "Mostrar panel" });
    expect(chip).toBeInTheDocument();

    fireEvent.click(chip);
    await waitFor(() =>
      expect(screen.getByLabelText("SpeakAssist", { selector: "main" })).toBeInTheDocument(),
    );
  });

  it("drags the floating chip without restoring the panel on the release click", async () => {
    await renderApp();
    fireEvent.click(screen.getAllByRole("button", { name: "Ocultar panel" })[0]);
    const chip = await screen.findByRole("button", { name: "Mostrar panel" });
    const startDraggingMock = getCurrentWindowMock.mock.results[0]?.value.startDragging as
      | ReturnType<typeof vi.fn>
      | undefined;

    fireEvent.mouseDown(chip, { button: 0, clientX: 10, clientY: 10 });
    fireEvent.mouseMove(chip, { clientX: 60, clientY: 10 });
    fireEvent.click(chip);

    expect(startDraggingMock).toHaveBeenCalledTimes(1);
    expect(screen.queryByLabelText("SpeakAssist", { selector: "main" })).not.toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Mostrar panel" })).toBeInTheDocument();
  });

  it("positions and resizes the layer-shell overlay surface on mount", async () => {
    mockSurfaceMode(true);
    await renderApp();

    await waitFor(() =>
      expect(invokeMock).toHaveBeenCalledWith("overlay_move", { x: 1528, y: 12 }),
    );
    expect(invokeMock).toHaveBeenCalledWith("overlay_resize", { width: 380, height: 600 });

    fireEvent.click(screen.getAllByRole("button", { name: "Ocultar panel" })[0]);
    await waitFor(() =>
      expect(invokeMock).toHaveBeenCalledWith("overlay_resize", { width: 56, height: 56 }),
    );
  });

  it("drags the layer-shell chip with the pointer deltas from the compositor", async () => {
    mockSurfaceMode(true);
    await renderApp();
    fireEvent.click(screen.getAllByRole("button", { name: "Ocultar panel" })[0]);
    const chip = await screen.findByRole("button", { name: "Mostrar panel" });
    const startDraggingMock = getCurrentWindowMock.mock.results[0]?.value.startDragging as
      | ReturnType<typeof vi.fn>
      | undefined;
    invokeMock.mockClear();

    const positions = [
      { x: 1000, y: 100 },
      { x: 1050, y: 120 },
    ];
    invokeMock.mockImplementation(async (command: string) => {
      if (command === "overlay_cursor_position") {
        return positions.shift() ?? null;
      }
      return true;
    });

    fireEvent.mouseDown(chip, { button: 0, clientX: 10, clientY: 10 });
    fireEvent.mouseMove(window, { clientX: 60, clientY: 30 });

    await waitFor(() =>
      expect(invokeMock).toHaveBeenCalledWith("overlay_move", { x: 1578, y: 32 }),
    );
    fireEvent.mouseUp(window);
    fireEvent.click(chip);

    expect(startDraggingMock).not.toHaveBeenCalled();
    expect(screen.getByRole("button", { name: "Mostrar panel" })).toBeInTheDocument();
  });

  it("uses the compositor's usable area to sit exactly on the top-right corner", async () => {
    mockSurfaceMode(true, { width: 1850, height: 1060 });
    await renderApp();

    await waitFor(() =>
      expect(invokeMock).toHaveBeenCalledWith("overlay_move", { x: 1458, y: 12 }),
    );
  });

  it("resizes the overlay surface from the corner grip", async () => {
    mockSurfaceMode(true);
    await renderApp();
    const grip = screen.getByTestId("resize-grip");

    fireEvent.mouseDown(grip, { button: 0, clientX: 100, clientY: 100 });
    fireEvent.mouseMove(grip, { clientX: 160, clientY: 140 });
    fireEvent.mouseUp(grip);

    await waitFor(() =>
      expect(invokeMock).toHaveBeenCalledWith("overlay_resize", { width: 440, height: 640 }),
    );
  });

  it("clamps the restored panel back inside the monitor work area", async () => {
    await renderApp();
    fireEvent.click(screen.getAllByRole("button", { name: "Ocultar panel" })[0]);
    const chip = await screen.findByRole("button", { name: "Mostrar panel" });
    const windowMock = getCurrentWindowMock.mock.results[0]?.value as Record<string, unknown>;
    const innerPositionMock = windowMock.innerPosition as ReturnType<typeof vi.fn>;
    const setPositionMock = windowMock.setPosition as ReturnType<typeof vi.fn>;

    innerPositionMock.mockResolvedValue({ x: 1864, y: 1024 });

    fireEvent.click(chip);

    await waitFor(() =>
      expect(setPositionMock).toHaveBeenCalledWith(new LogicalPosition(1528, 468)),
    );
    expect(screen.getByLabelText("SpeakAssist", { selector: "main" })).toBeInTheDocument();
  });

  it("closes the app via the header close button", async () => {
    await renderApp();
    const closeMock = getCurrentWindowMock.mock.results[0]?.value.close as ReturnType<
      typeof vi.fn
    >;

    fireEvent.click(screen.getByRole("button", { name: "Cerrar" }));

    expect(closeMock).toHaveBeenCalledTimes(1);
  });

  it("returns to Idle and allows starting a new session after ending", async () => {
    await startSession();
    mockedStopSession.mockResolvedValue(endedStatus());

    fireEvent.click(screen.getByRole("button", { name: "Detener" }));
    await waitFor(() => expect(screen.getByText("Resumen")).toBeInTheDocument());

    fireEvent.click(screen.getByRole("button", { name: "Nueva sesión" }));
    await waitFor(() =>
      expect(screen.getByRole("button", { name: "Iniciar sesión" })).toBeInTheDocument(),
    );
  });

  it("shows the presentation only the first time, then persists its dismissal", async () => {
    render(<App />);
    expect(screen.getByAltText("Logo de SpeakAssist")).toBeInTheDocument();
    expect(screen.queryByLabelText("Modelo de IA")).not.toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "Comenzar" }));
    await waitFor(() => expect(screen.getByLabelText("Modelo de IA")).toBeEnabled());
    expect(localStorage.getItem("speakassist.presentationSeen")).toBe("1");

    fireEvent.click(screen.getAllByRole("button", { name: "Ocultar panel" })[0]);
    const chip = await screen.findByRole("button", { name: "Mostrar panel" });
    fireEvent.click(chip);
    await waitFor(() =>
      expect(screen.getByLabelText("SpeakAssist", { selector: "main" })).toBeInTheDocument(),
    );
    expect(screen.getByLabelText("Modelo de IA")).toBeInTheDocument();
    expect(screen.queryByAltText("Logo de SpeakAssist")).not.toBeInTheDocument();
  });
});