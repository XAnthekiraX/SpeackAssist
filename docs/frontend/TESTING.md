# Testing
> Testing strategy for the SpeakAssist overlay.

## Purpose

- Defines the frontend test layers and tools.

## Scope

Includes:

- Component tests.
- Hook tests.
- Integration tests with mocked transport.

Excludes:

- Backend testing. See `docs/backend/TESTING.md`.

## Definitions

- `Component test` = A test that renders a component.
- `Hook test` = A test of a custom hook in isolation.

## Tooling

- Runner: Vitest.
- Assertion library: Vitest (built-in).
- Renderer: React Testing Library.
- DOM environment: `jsdom` via Vitest environment.
- Mock transport: a fake WebSocket class and mocked `fetch`.

## Test Layers

### Component Tests

Required components:

- `IdleForm`: validation, submit disable rules, options rendering.
- `LanguageSelect`: default `auto`, option values.
- `ModelSelect`: loading state, empty state, selection.
- `AssistantBubble`: thinking, ready, failed variants.
- `ErrorNotice`: renders the given message.
- `ChatView`: bubble grouping by speaker, timestamp format, truncation at 200.
- `FloatingChip`: active and inactive status dot.
- `ToggleButton`: renders the correct `aria-label` per state.

### Hook Tests

Required hooks:

- `useSession`: start, stop, export lifecycle and state transitions.
- `useEvents`: reconnect after close, ignore foreign session ids, handle each event type.
- `useModels`: success and failure states.
- `useHotkey`: registration and validation of combinations.

### Integration Tests

Required scenarios:

- Start flow: fill form, mock model load, mock `POST /api/v1/sessions`, assert Active State renders.
- Event flow: fake WebSocket emits `question_detected`, `suggestion_ready`, assert the suggested answer renders in `AssistantBubble`.
- Failure flow: fake WebSocket emits `suggestion_failed`, assert error notice and active session.
- Stop and export flow: mock stop and export responses, assert Ended State and "Exportado".
- Toggle flow: toggle to Floating Chip and back.

## Mocking

- `fetch` is mocked per endpoint.
- The WebSocket is replaced by a test double that dispatches event payloads.
- No real backend is contacted in tests.

## Coverage Targets

- Coverage of `src/components` and `src/hooks` MUST be at least 80%.
- Coverage of `src/api` MUST be at least 60%.
- Tests MUST run without a running backend sidecar.

## Rules

- User-facing text assertions use the Spanish values from `es.json`.
- Tests MUST not assert on layout styles.
- Each test MUST be isolated and reset shared state after run.

## Related Documents

- `FRONTEND.md`
- `COMPONENTS.md`
- `STATE_MANAGEMENT.md`
- `API.md`