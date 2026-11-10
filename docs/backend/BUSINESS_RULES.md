# Business Rules
> Business and orchestration rules for the SpeakAssist backend.

## Purpose

- Defines session invariants.
- Defines detection, generation, and export rules.
- Defines prompt construction and output parsing.

## Scope

Includes:

- Session lifecycle rules.
- Audio and transcription rules.
- Question detection rules.
- Answer generation rules.
- Export rules.

Excludes:

- Validation rules. See `VALIDATIONS.md`.

## Definitions

- `Active session` = A session with status `active`.
- `Ended session` = A session with status `ended`.
- `Pause` = A silence period after a speech segment.

## Session Invariants (Unified Application)

- At most one `active` session exists at any time within the backend sidecar.
- Creating a session while another is active returns `SESSION_ALREADY_ACTIVE`.
- Stopping an already ended session returns `SESSION_NOT_ACTIVE`.
- Exporting a non-ended session returns `SESSION_NOT_ENDED`.
- Closing the audio WebSocket automatically stops the active session.
- A session `stop` prevents further audio ingestion and answer generation.

- At most one `active` session exists at any time.
- Creating a session while another is active returns `SESSION_ALREADY_ACTIVE`.
- Stopping an already ended session returns `SESSION_NOT_ACTIVE`.
- Exporting a non-ended session returns `SESSION_NOT_ENDED`.
- Closing the audio WebSocket automatically stops the active session.
- A session `stop` prevents further audio ingestion and answer generation.

## Audio and Transcription Rules

- Audio frames are PCM 16-bit little-endian, mono, 16 kHz.
- Frames MUST be processed in reception order.
- The Whisper engine runs on CPU with model `small` and int8 quantization.
- The backend buffers audio and submits chunks to Whisper in sequence.
- Near-silent chunks (RMS below the engine threshold) are discarded before transcription; silence never produces segments or locks the interview language.
- Chunks are transcribed by a single ordered worker per session, so audio ingestion never blocks on the model; the session survives slow transcription (no capturer timeouts).
- Each Whisper result is stored as a `TranscriptSegment`.
- Each segment is tagged with the speaker active when its audio was RECEIVED (not when it is transcribed), so audio captured before a speaker toggle keeps its original speaker even when Whisper processes it afterwards.
- The interview language is set from the first transcript segment when the override is `null`.
- The interview language is set from the first transcript segment when the override is `null`.
- The interview language override MUST disable the override after the first transcript. This is a legacy configuration retained for backward compatibility; the current pipeline auto-detects the language from audio.

## Question Detection Rules

- **Pause-based automatic detection is disabled.** Question detection is driven by the manual **Entrevistador/Yo toggle** (see Speaker Toggle Rules).
- The `QuestionDetector` module and its thresholds remain in the codebase but MUST NOT be invoked by the transcription pipeline.

## Speaker Toggle Rules

- A session has a `speaker_mode`: `interviewer` (default) or `user`.
- Every transcript segment is tagged with the `speaker` active at the moment it was ingested.
- `POST /sessions/{id}/speaker` with `speaker: interviewer` only switches the mode.
- `POST /sessions/{id}/speaker` with `speaker: user`:
  - The last `interviewer` segment becomes the current question (appended in order, monotonic id).
  - Answer generation starts for that question (async `question_detected` + `suggestion_ready`/`suggestion_failed`).
  - If the last `interviewer` segment is already registered as a question, the existing `QUESTION_ALREADY_ANSWERED` rule applies.
  - If no `interviewer` segment exists yet, the request fails with `NO_INTERVIEWER_SEGMENT`.
- Any speaker toggle ends the previous speaker turn: in `latest` translation mode the finished bubble is translated at that moment. The toggle route drains the transcription backlog before finalizing the turn, so the finished bubble contains the whole turn (no truncated tail misattributed to the new speaker).
- Question ids are monotonic integers starting at `1`.

## Real-Time Translation Rules

- The translation unit is the conversation bubble (a speaker turn = consecutive segments of the same speaker), translated to Spanish through the Google Translate web endpoint (`infrastructure/google_translate_client.py`).
- `all`: the whole bubble is translated as it accumulates — each new segment re-translates the accumulated bubble text (latest-wins supersedes stale accumulations), so the translation covers the whole result, not just the last fragment. Every bubble ends up translated.
- `latest`: no translation happens during speech; when the turn ends (speaker toggle, silence, or a pause gap longer than `PAUSE_QUESTION_THRESHOLD_MS`), the whole finished bubble is translated once. Only the most recent bubble is translated: a newer finished turn supersedes an older one (latest-wins), so previous bubbles have no translation.
- The translation mode is `all` (default) or `latest`, set via `POST /sessions/{id}/translation-mode`.
- `all`: the whole bubble is translated as it accumulates — each new segment re-translates the accumulated bubble text (latest-wins supersedes stale accumulations), so the translation covers the whole result, not just the last fragment. Every bubble ends up translated.
- `latest`: no translation happens during speech; when the turn ends (speaker toggle, silence, or a pause gap longer than `PAUSE_QUESTION_THRESHOLD_MS`), the whole finished bubble is translated once. Only the most recent bubble is translated: a newer finished turn supersedes an older one (latest-wins), so previous bubbles have no translation.
- A bubble already in Spanish (`language == "es"`) is skipped.
- A successful translation emits `segment_translated` keyed on the LAST segment id of the bubble, with the whole bubble text translated to Spanish.
- A successful translation is also persisted on that last segment (`TranscriptSegment.translated_text`), so the Markdown export renders the chat log with original + translation.
- When the session ends (stop route or audio connection close), the current turn is finalized and the translation queue is drained before teardown, so in `latest` mode the last bubble is always translated and persisted.
- A translation failure is logged at `warning` and emits no event; the session keeps running.

## Answer Generation Rules

- Generation starts for the most recent detected question (the last `interviewer` segment when the toggle switches to `user`).
- Generation for a question MUST run exactly once. A repeated generation attempt returns `QUESTION_ALREADY_ANSWERED` on the events channel.
- The suggestion is a SINGLE context-aware answer (not key points): technical questions are answered technically using the conversation; questions about the candidate use the interview context.
- The context window contains the pre-session context (when provided), the last `MAX_CONTEXT_QUESTIONS` conversation bubbles (both speakers, in chat order), and the current question.
- When the window reaches `MAX_CONTEXT_QUESTIONS`, the oldest bubble is evicted.
- The default `MAX_CONTEXT_QUESTIONS` is `5`.
- One prompt requests the Spanish translation, the suggested answer (in the interview language), and its Spanish translation.
- When the session has a CEFR answer level (`a1`–`c2`), the prompt instructs the model to write the ANSWER at that level: only vocabulary and grammar appropriate for it. Without a level, the instruction block is omitted.
- The prompt MUST use the structure defined below.
- Ollama parameters: `temperature = 0.3`, `num_predict = 500`, `stream = false`.
- The generation timeout is 60 seconds. On timeout, emit `suggestion_failed` with `OLLAMA_TIMEOUT`.
- On any generation failure, emit `suggestion_failed` and continue the session.
- When the model output fails to parse (`ANSWER_PARSE_ERROR`), the generation is retried once before emitting `suggestion_failed`.

## Prompt Structure

The assistant prompt MUST contain:

```text
You are an interview assistant. Answer only inside the requested structure.

{context_block}CONVERSATION SO FAR:
[interviewer] {text}
[user] {text}
...

Suggest exactly ONE answer to the interviewer question below. If the question
is technical or not about the candidate's profile, answer it technically using
the conversation context. If the question is about the candidate, base the
answer on the interview context provided.

{answer_level_instruction}INTERVIEWER QUESTION IN {language}: {question_text}

Return exactly:
TRANSLATION: the question translated to Spanish.
ANSWER: the suggested answer in {language}.
ANSWER TRANSLATION: the suggested answer translated to Spanish.
```

Where `{context_block}` expands to `INTERVIEW CONTEXT:\n{pre_session_context}\n\n` when a pre-session context was provided, and to an empty string otherwise.

Rules:

- The history section lists the last `MAX_CONTEXT_QUESTIONS` conversation bubbles (consecutive same-speaker segments grouped together, both speakers).
- The `INTERVIEW CONTEXT:` block is omitted when the session has no pre-session context.
- The `{answer_level_instruction}` block expands to `Write the ANSWER at CEFR language level {LEVEL}: use only vocabulary and grammar appropriate for that level.\n\n` when the session has an answer level, and to an empty string otherwise. It only affects the ANSWER, never the translations.
- The output MUST contain `TRANSLATION:`, `ANSWER:`, and `ANSWER TRANSLATION:` markers.
- The answer is a single response, in the interview language, at most `MAX_ANSWER_LENGTH` (500) characters.

## Output Parsing Rules

- Locate `TRANSLATION:`, `ANSWER:`, and `ANSWER TRANSLATION:` markers case-insensitively.
- An optional markdown code fence around the model output is stripped before parsing.
- Surrounding quotes around the values are removed.
- Missing markers, an empty answer, or an answer longer than `MAX_ANSWER_LENGTH` (500) characters produce a parse failure and emit `suggestion_failed` with `ANSWER_PARSE_ERROR`.

## Export Rules

- Export requires an `ended` session.
- Export is manual and can run more than once.
- The file name is `interview-YYYYMMDD-HHMMSS.md` in UTC.
- The file is written to `EXPORT_DIR`.
- A repeated export overwrites the file for the same session id only when the name collides.
- On success, return `ExportResponse`.
- On write failure, return `EXPORT_ERROR`.

## Export Content Order

1. Headings (Spanish labels) with the session id, date, language, and model.
2. Pre-session context section.
3. The chat log: transcript segments grouped into speaker-turn bubbles in time order, with `mm:ss` timestamps. Consecutive segments of the same speaker form one bubble, unless the gap between them is longer than `PAUSE_QUESTION_THRESHOLD_MS` — that pause starts a new bubble, matching the pause split the chat overlay applies, so every bubble the user saw during the session renders as its own paragraph. Each bubble shows the original text (`**Original ({language}):**`) and, when available, its Spanish translation persisted on the bubble's last segment (`**Traducción (ES):**`). Bubbles in Spanish or without a translation render only the original.
4. Suggested answers attached to the bubble of their question: the answer in the interview language (`**Respuesta sugerida:**`) and its Spanish translation (`**Traducción de la respuesta (ES):**`). A question without a generated answer renders `_No se generó respuesta sugerida._`.
5. Defensive annex `Preguntas y respuestas sugeridas` for questions whose source segment is unknown or missing from the transcript; such questions are never dropped from the export.

## Language Rules

- Detected or selected languages are `en` and `pt`.
- The translation target is always Spanish.
- The answer is in the interview language plus its Spanish translation.
- The interface language is independent of the interview language.

## Related Documents

- `MODULES.md`
- `ENDPOINTS.md`
- `DTOs.md`
- `INTEGRATIONS.md`