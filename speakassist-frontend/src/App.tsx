import { LogicalPosition, LogicalSize } from "@tauri-apps/api/dpi";
import { currentMonitor, getCurrentWindow } from "@tauri-apps/api/window";
import { useCallback, useEffect, useRef, useState } from "react";
import type { MouseEvent } from "react";
import { cursorPosition, isOverlaySurface, moveOverlay, resizeOverlay, usableOverlayArea } from "./api/overlay";
import { clampToWorkArea } from "./api/window";
import { ActivePanel } from "./components/ActivePanel/ActivePanel";
import { CloseButton } from "./components/CloseButton";
import { EndedView } from "./components/EndedView/EndedView";
import { ErrorNotice } from "./components/ErrorNotice";
import { FloatingChip } from "./components/FloatingChip";
import { IdleForm } from "./components/IdleForm/IdleForm";
import { PresentationView } from "./components/PresentationView/PresentationView";
import { ResizeGrip } from "./components/ResizeGrip";
import type { SurfaceSize } from "./components/ResizeGrip";
import { StatusDot } from "./components/StatusDot";
import { ToggleButton } from "./components/ToggleButton";
import type { Question, SessionSummary } from "./domain/types";
import { useDraggable } from "./hooks/useDraggable";
import { useHotkey } from "./hooks/useHotkey";
import { useModels } from "./hooks/useModels";
import { useBackendHealth } from "./hooks/useBackendHealth";
import { usePresentation } from "./hooks/usePresentation";
import { useSession } from "./hooks/useSession";
import { defaultLocale, getT } from "./i18n";

const PANEL_WIDTH = 380;
const PANEL_HEIGHT = 600;
const WINDOW_MARGIN = 12;
const MIN_WIDTH = 280;
const MIN_HEIGHT = 160;
const CHIP_SIZE = 56;
/** Margen de seguridad al arrastrar dentro del área útil del monitor. */
const OVERLAY_MARGIN = 4;
const DEFAULT_HOTKEY = "Ctrl+Alt+S";

interface OverlayBounds {
  x: number;
  y: number;
  width: number;
  height: number;
}

export default function App() {
    const [visible, setVisible] = useState(true);
    const [hotkey, setHotkey] = useState(DEFAULT_HOTKEY);
    const [announcement, setAnnouncement] = useState("");
    const [overlayMode, setOverlayMode] = useState(false);
    const [panelSize, setPanelSize] = useState<SurfaceSize>({
        width: PANEL_WIDTH,
        height: PANEL_HEIGHT,
    });
    const { models, error: modelsError, reload: reloadModels } = useModels();
    const { status: backendStatus } = useBackendHealth(() => {
      void reloadModels?.();
    });
    const { seen: presentationSeen, dismiss: dismissPresentation } = usePresentation();
    const { session, exportStatus, start, stop, exportSession, setSpeaker, setTranslationMode, reset } = useSession();
    const widthRef = useRef(PANEL_WIDTH);
    const panelSizeRef = useRef<SurfaceSize>(panelSize);
    const overlayPositionRef = useRef({ x: WINDOW_MARGIN, y: WINDOW_MARGIN });
    const overlayBoundsRef = useRef<OverlayBounds>({ x: 0, y: 0, width: 0, height: 0 });

    const clampOverlay = useCallback(
        (position: { x: number; y: number }, size: SurfaceSize) =>
            clampToWorkArea(position, overlayBoundsRef.current, size, OVERLAY_MARGIN),
        [],
    );

    /**
     * Arrastre en modo layer-shell: la superficie se mueve con márgenes.
     *
     * La posición guardada es la del puntero (sin recortar) y el área útil solo
     * recorta lo que se pinta. Así, al llegar a un borde y volver, el panel no
     * se despega del cursor: el recorrido se conserva y el panel reacciona en
     * cuanto el puntero vuelve a entrar en la zona válida.
     */
    const moveOverlayBy = useCallback(
        (dx: number, dy: number) => {
            const size: SurfaceSize = visible
                ? panelSizeRef.current
                : { width: CHIP_SIZE, height: CHIP_SIZE };
            const next = {
                x: overlayPositionRef.current.x + dx,
                y: overlayPositionRef.current.y + dy,
            };
            overlayPositionRef.current = next;
            const clamped = clampOverlay(next, size);
            void moveOverlay(clamped.x, clamped.y).catch(() => undefined);
        },
        [clampOverlay, visible],
    );

    /** Al soltar, el panel vuelve a quedar completamente dentro del área útil. */
    const settleOverlay = useCallback(() => {
        const size: SurfaceSize = visible
            ? panelSizeRef.current
            : { width: CHIP_SIZE, height: CHIP_SIZE };
        const clamped = clampOverlay(overlayPositionRef.current, size);
        overlayPositionRef.current = clamped;
        void moveOverlay(clamped.x, clamped.y).catch(() => undefined);
    }, [clampOverlay, visible]);

    const chipDrag = useDraggable({
        moveBy: overlayMode ? moveOverlayBy : undefined,
        readCursor: overlayMode ? cursorPosition : undefined,
        onDragEnd: overlayMode ? settleOverlay : undefined,
    });

    const sessionActive = session?.status === "active";
    const sessionRole = session?.status === "active" ? "active" : session ? "ended" : null;
    const previousRoleRef = useRef<string | null>(null);

    const backendReady = backendStatus === "ready";

    useHotkey({ hotkey, onToggle: () => setVisible(value => !value) });

    useEffect(() => {
        void (async () => {
            const monitor = await currentMonitor();
            const overlay = await isOverlaySurface();
            setOverlayMode(overlay);
            if (!monitor) {
                return;
            }
            const scale = monitor.scaleFactor;
            const width = monitor.size.width / scale;
            const height = monitor.size.height / scale;
            overlayBoundsRef.current = { x: 0, y: 0, width, height };
            if (overlay) {
                const usable = await usableOverlayArea();
                const area = usable ?? { width, height };
                overlayBoundsRef.current = { x: 0, y: 0, width: area.width, height: area.height };
                const position = {
                    x: Math.round(area.width - PANEL_WIDTH - WINDOW_MARGIN),
                    y: WINDOW_MARGIN,
                };
                overlayPositionRef.current = position;
                await moveOverlay(position.x, position.y);
                await resizeOverlay(PANEL_WIDTH, PANEL_HEIGHT);
                return;
            }
            const x = Math.round(monitor.position.x / scale + width - PANEL_WIDTH - WINDOW_MARGIN);
            const y = Math.round(monitor.position.y / scale + WINDOW_MARGIN);
            await getCurrentWindow().setPosition(new LogicalPosition(x, y));
        })().catch(() => undefined);
    }, []);

    useEffect(() => {
        const previous = previousRoleRef.current;
        if (sessionRole === "active" && previous !== "active") {
            setAnnouncement(getT(defaultLocale, "common.sessionStarted"));
        } else if (sessionRole === "ended" && previous !== "ended") {
            setAnnouncement(getT(defaultLocale, "common.sessionEnded"));
        }
        previousRoleRef.current = sessionRole;
    }, [sessionRole]);

    useEffect(() => {
        const windowApi = getCurrentWindow();
        let unlisten: (() => void) | null = null;

        void windowApi
            .onResized(({ payload }) => {
                const width = payload?.width;
                if (typeof width === "number" && width >= MIN_WIDTH) {
                    widthRef.current = width;
                }
            })
            .then(unlistenFn => {
                unlisten = unlistenFn;
            });

        return () => {
            unlisten?.();
        };
    }, []);

    useEffect(() => {
        void (async () => {
            const windowApi = getCurrentWindow();
            if (overlayMode) {
                const size: SurfaceSize = visible
                    ? panelSizeRef.current
                    : { width: CHIP_SIZE, height: CHIP_SIZE };
                await resizeOverlay(size.width, size.height);
                const target = clampOverlay(overlayPositionRef.current, size);
                overlayPositionRef.current = target;
                await moveOverlay(target.x, target.y);
                return;
            }
            if (visible) {
                const scale = await windowApi.scaleFactor();
                const panelWidth = widthRef.current / scale;
                await windowApi.setSize(new LogicalSize(panelWidth, PANEL_HEIGHT));
                const monitor = await currentMonitor();
                if (monitor) {
                    const workArea = monitor.workArea ?? { position: monitor.position, size: monitor.size };
                    const bounds = {
                        x: workArea.position.x / scale,
                        y: workArea.position.y / scale,
                        width: workArea.size.width / scale,
                        height: workArea.size.height / scale,
                    };
                    const current = await windowApi.innerPosition();
                    const target = clampToWorkArea(
                        { x: current.x / scale, y: current.y / scale },
                        bounds,
                        { width: panelWidth, height: PANEL_HEIGHT },
                        WINDOW_MARGIN,
                    );
                    await windowApi.setPosition(new LogicalPosition(target.x, target.y));
                }
            } else {
                await windowApi.setSize(new LogicalSize(CHIP_SIZE, CHIP_SIZE));
            }
        })();
    }, [visible, overlayMode, clampOverlay]);

    /** Redimensionado por la esquina (la superficie overlay no tiene bordes). */
    const handleResize = useCallback(
        (size: SurfaceSize) => {
            panelSizeRef.current = size;
            setPanelSize(size);
            void resizeOverlay(size.width, size.height).catch(() => undefined);
            const target = clampOverlay(overlayPositionRef.current, size);
            overlayPositionRef.current = target;
            void moveOverlay(target.x, target.y).catch(() => undefined);
        },
        [clampOverlay],
    );

    const handleHeaderMouseDown = useCallback(
        (event: MouseEvent<HTMLElement>) => {
            if ((event.target as HTMLElement | null)?.closest("button")) {
                return;
            }
            chipDrag.onMouseDown(event);
        },
        [chipDrag.onMouseDown],
    );

    if (!visible) {
        return (
            <div className="flex h-full w-full items-center justify-center">
                <FloatingChip
                    sessionActive={sessionActive}
                    onClick={chipDrag.onClick(() => setVisible(true))}
                    onMouseDown={chipDrag.onMouseDown}
                />
            </div>
        );
    }

    const lastQuestion: Question | null =
        session && session.questions.length > 0 ? (session.questions[session.questions.length - 1] ?? null) : null;

    const summary: SessionSummary | null = session
        ? {
              questionCount: session.questions.length,
              segmentCount: session.segments.length,
              language: session.language,
              model: session.model,
          }
        : null;

    const overlayBounds = overlayBoundsRef.current;

    return (
        <main
            className="glass-panel relative flex h-full w-full flex-col overflow-hidden"
            aria-label={getT(defaultLocale, "app.title")}
        >
            <span className="sr-only" role="status" aria-live="polite">
                {announcement}
            </span>
            <header
                {...(!overlayMode ? { "data-tauri-drag-region": "deep" } : {})}
                onMouseDown={overlayMode ? handleHeaderMouseDown : undefined}
                className={`flex shrink-0 items-center gap-2.5 border-b border-border px-4 py-2.5 ${
                    overlayMode ? "cursor-grab active:cursor-grabbing" : ""
                }`}
            >
                <StatusDot active={sessionActive} />
                <div className="flex min-w-0 flex-col leading-tight">
                    <h1 className="truncate text-body font-semibold tracking-wide text-text-primary">
                        {getT(defaultLocale, "app.title")}
                    </h1>
                    {sessionRole === "active" && session ? (
                        <span className="truncate text-transcript text-text-secondary">
                            {getT(defaultLocale, "active.sessionId", { id: session.sessionId.slice(0, 8) })}
                        </span>
                    ) : null}
                </div>
                <div className="ml-auto flex shrink-0 items-center gap-1">
                    <ToggleButton visible onClick={() => setVisible(false)} />
                    <CloseButton onClick={() => void getCurrentWindow().close()} />
                </div>
            </header>

            <div className="max-h-[70vh] flex-1 overflow-y-auto px-4 py-3">
                {sessionRole === "active" && session ? (
                    <ActivePanel
                        speaker={session.speaker}
                        translationMode={session.translationMode}
                        suggestion={session.suggestion}
                        suggestionStatus={session.suggestionStatus}
                        lastError={session.lastError}
                        segments={session.segments}
                        onSpeakerChange={speaker => void setSpeaker(speaker)}
                        onTranslationModeChange={mode => void setTranslationMode(mode)}
                        onStop={() => void stop()}
                    />
                ) : sessionRole === "ended" && session && summary ? (
                    <EndedView
                        summary={summary}
                        lastQuestion={lastQuestion}
                        exportStatus={exportStatus}
                        onExport={exportSession}
                        onNewSession={reset}
                    />
                ) : !presentationSeen ? (
                    <PresentationView onStart={dismissPresentation} />
                ) : !backendReady ? (
                    <div className="flex flex-col items-center justify-center py-12 px-4">
                        <ErrorNotice
                            message={getT(defaultLocale, "common.connectionError")}
                        />
                    </div>
                ) : (
                    <IdleForm
                        models={models}
                        modelsError={modelsError}
                        hotkey={hotkey}
                        onHotkeyChange={setHotkey}
                        onStart={start}
                    />
                )}
            </div>

            {overlayMode ? (
                <ResizeGrip
                    size={panelSize}
                    min={{ width: MIN_WIDTH, height: MIN_HEIGHT }}
                    max={{ width: overlayBounds.width, height: overlayBounds.height }}
                    onResize={handleResize}
                />
            ) : null}
        </main>
    );
}
