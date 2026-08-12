# Modules
> Module boundaries, capabilities, and status for the SpeakAssist backend.

## Purpose

- Defines the backend domain modules.
- Defines each module's capabilities, dependencies, and implementation status.
- Defines the implementation order for the executor.

## Scope

Includes:

- The module list for the MVP backend.

Excludes:

- Endpoint specifications. See `ENDPOINTS.md`.
- Data-layer entities. The project has no database.

## Definitions

- `Module` = A domain grouping with a single responsibility.

## Module List

| Module | Responsibility | Status |
|--------|----------------|--------|
| Session | Session lifecycle, speaker mode, and in-memory state | Planned |
| Transcription | Audio ingestion, Whisper transcription, speaker tagging | Planned |
| Translation | Real-time segment translation to Spanish | Planned |
| QuestionDetection | Silenced-based question detection (superseded by the speaker toggle) | Planned |
| Assistant | Answer generation, question translation, context window | Planned |
| Export | Markdown export of a session | Planned |

## Session

Capabilities:

- Create and start a session.
- Stop a session.
- Retrieve a session status.
- Hold the single-active-session invariant.
- Store pre-session context, selected model, language override, and CEFR answer level.
- Store transcript segments (including per-bubble translations persisted by Translation), questions, and suggested answers in memory.
- Derive speaker-turn bubbles through the shared domain helper `group_conversation_bubbles` (`ConversationBubble`), reused by the Assistant context window and the Markdown export so both render the same conversation grouping. When a pause threshold is provided, a gap longer than it starts a new bubble for the same speaker (mirroring the live pause split).

Dependencies:

- None.

Depends on: None.

## Transcription

Capabilities:

- Accept an audio WebSocket connection.
- Buffer PCM 16-bit mono 16 kHz audio.
- Send audio chunks to the Whisper engine in sequence.
- Queue chunks to a single ordered worker per session so ingestion never blocks on the model.
- Transcribe segments with `faster-whisper` on CPU, skipping near-silent chunks.
- Detect the interview language from the first transcript segment.
- Append each transcript segment to the active session.
- Tag each segment with the speaker role active when the audio was received (not when it is transcribed), so a speaker toggle never relabels pending audio.
- Hand segments to the Translation module.

Dependencies:

- `Session` for the active session state.
- `infrastructure/whisper_engine.py`.
- `Translation`.

## Translation

Capabilities:

- Translate a whole conversation bubble (speaker turn) to Spanish through the Google Translate web endpoint (`infrastructure/google_translate_client.py`).
- Support `latest` mode (only the most recent bubble, translated once at turn end: speaker toggle, silence, or pause gap) and `all` mode (every bubble, re-translated continuously as it accumulates; the default).
- End a bubble on speaker change, silence, or a pause gap; end it explicitly on the speaker toggle.
- Before session teardown (stop route or audio connection close), finalize the current turn and drain the translation queue so the last bubble is translated and persisted in `latest` mode.
- Emit `segment_translated` keyed on the last segment id of the bubble for each successful translation.
- Persist each successful translation on that last segment (`TranscriptSegment.translated_text`) so the Markdown export renders the chat log with original + translation.
- Skip bubbles already in Spanish.

Dependencies:

- `Session`.
- `infrastructure/google_translate_client.py`.

## QuestionDetection

Capabilities:

- Classify a paused transcript segment as a question candidate.
- Emit an event when a question is detected.
- Append the detected question to the active session.

Dependencies:

- `Session`.

## Assistant

Capabilities:

- Build the model prompt from the optional pre-session context (block omitted when absent), the last `MAX_CONTEXT_QUESTIONS` conversation bubbles (pause-split like the chat overlay and the export), and the current question.
- Request a Suggested Answer from Ollama.
- Translate the question to Spanish.
- Generate exactly ONE context-aware suggested answer in the interview language and its Spanish translation.
- Adapt the suggested answer to the session's CEFR answer level (`a1`–`c2`) when one is set.
- Parse and validate the model output, tolerating surrounding quotes and an optional markdown code fence.
- Retry generation once when the model output fails to parse.
- Store the Suggested Answer in the session.

Dependencies:

- `Session`.
- `infrastructure/ollama_client.py`.

## Export

Capabilities:

- Generate a Markdown file for an ended session.
- Render the session as a chat log: speaker-turn bubbles in time order with `mm:ss` timestamps, each with the original text and its Spanish translation (from `TranscriptSegment.translated_text`) when available. Bubbles are split on pauses longer than `PAUSE_QUESTION_THRESHOLD_MS`, so the export shows the same bubbles the chat overlay did.
- Attach each suggested answer (answer + Spanish translation) to the bubble of its question; render orphan questions in a final annex.
- Write the file to `EXPORT_DIR`.
- Return the generated file path.

Dependencies:

- `Session` (ended sessions only).
- `infrastructure/markdown_writer.py`.

## Implementation Order

1. Session
2. Transcription
3. Translation
4. Assistant
5. Export

Each module MUST be implemented and verified before starting the next one.

## Related Documents

- `BACKEND.md`
- `ENDPOINTS.md`
- `BUSINESS_RULES.md`