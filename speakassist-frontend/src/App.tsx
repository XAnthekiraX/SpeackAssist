import { invoke } from "@tauri-apps/api/core";
import { LogicalPosition, LogicalSize } from "@tauri-apps/api/dpi";
import { currentMonitor, getCurrentWindow } from "@tauri-apps/api/window";
import { useEffect, useRef, useState } from "react";
import { clampToWorkArea } from "./api/window";
import { ActivePanel } from "./components/ActivePanel/ActivePanel";
import { CloseButton } from "./components/CloseButton";
import { EndedView } from "./components/EndedView/EndedView";
import { FloatingChip } from "./components/FloatingChip";
import { IdleForm } from "./components/IdleForm/IdleForm";
import { PresentationView } from "./components/PresentationView/PresentationView";
import { StatusDot } from "./components/StatusDot";
import { ToggleButton } from "./components/ToggleButton";
import type { Question, SessionSummary } from "./domain/types";
import { useDraggable } from "./hooks/useDraggable";
import { useHotkey } from "./hooks/useHotkey";
import { useModels } from "./hooks/useModels";
import { usePresentation } from "./hooks/usePresentation";
import { useSession } from "./hooks/useSession";
import { defaultLocale, getT } from "./i18n";

const PANEL_WIDTH = 380;
const PANEL_HEIGHT = 600;
const WINDOW_MARGIN = 12;
const MIN_WIDTH = 280;
const CHIP_SIZE = 56;
const DEFAULT_HOTKEY = "Ctrl+Alt+S";

export default function App() {
    const [visible, setVisible] = useState(true);
    const [hotkey, setHotkey] = useState(DEFAULT_HOTKEY);
    const [announcement, setAnnouncement] = useState("");
    const { models, error: modelsError } = useModels();
    const { seen: presentationSeen, dismiss: dismissPresentation } = usePresentation();
    const { session, exportStatus, start, stop, exportSession, setSpeaker, setTranslationMode, reset } = useSession();
    const widthRef = useRef(PANEL_WIDTH);
    const chipDrag = useDraggable();

    const sessionActive = session?.status === "active";
    const sessionRole = session?.status === "active" ? "active" : session ? "ended" : null;
    const previousRoleRef = useRef<string | null>(null);

    useHotkey({ hotkey, onToggle: () => setVisible(value => !value) });

    useEffect(() => {
        void (async () => {
            const monitor = await currentMonitor();
            if (monitor) {
                const scale = monitor.scaleFactor;
                const x = Math.round(monitor.position.x / scale + monitor.size.width / scale - PANEL_WIDTH - 12);
                const y = Math.round(monitor.position.y / scale + 12);
                await getCurrentWindow().setPosition(new LogicalPosition(x, y));
            }
        })().catch(() => undefined);
    }, []);

    useEffect(() => {
        void invoke<boolean>("set_always_on_top", { value: true }).catch(() => undefined);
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
    }, [visible]);

    if (!visible) {
        return (
            <div className="flex h-full w-full items-center justify-center">
                <FloatingChip
                    sessionActive={sessionActive}
                    onClick={chipDrag.onClick(() => setVisible(true))}
                    onMouseDown={chipDrag.onMouseDown}
                    onMouseMove={chipDrag.onMouseMove}
                    onMouseUp={chipDrag.onMouseUp}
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

    return (
        <main
            className="glass-panel flex h-full w-full flex-col overflow-hidden"
            aria-label={getT(defaultLocale, "app.title")}
        >
            <span className="sr-only" role="status" aria-live="polite">
                {announcement}
            </span>
            <header
                data-tauri-drag-region="deep"
                className="flex shrink-0 items-center gap-2.5 border-b border-border px-4 py-2.5"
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
        </main>
    );
}
