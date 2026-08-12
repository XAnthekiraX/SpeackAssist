import { useState } from "react";
import { HttpRequestError } from "../../api/client";
import { defaultLocale, getT } from "../../i18n";
import type { AnswerLevel, InterviewLanguage, ModelInfo } from "../../domain/types";
import { ContextEditor } from "./ContextEditor";
import { LanguageLevelSelect } from "./LanguageLevelSelect";
import { LanguageSelect } from "./LanguageSelect";
import { ModelSelect } from "./ModelSelect";
import { HotkeySettings } from "./HotkeySettings";

const MAX_CONTEXT_LENGTH = 10000;

export interface StartValues {
  context: string;
  language: InterviewLanguage;
  model: string;
  answerLevel: AnswerLevel | null;
}

interface IdleFormProps {
  models: ModelInfo[] | null;
  modelsError: boolean;
  hotkey: string;
  onHotkeyChange: (value: string) => void;
  onStart: (values: StartValues) => Promise<void>;
}

export function IdleForm({
  models,
  modelsError,
  hotkey,
  onHotkeyChange,
  onStart,
}: IdleFormProps) {
  const [context, setContext] = useState("");
  const [includeContext, setIncludeContext] = useState(false);
  const [answerLevel, setAnswerLevel] = useState<AnswerLevel | null>(null);
  const [language, setLanguage] = useState<InterviewLanguage>("auto");
  const [model, setModel] = useState<string | null>(null);
  const [touched, setTouched] = useState<Record<string, boolean>>({});
  const [submitError, setSubmitError] = useState<string | null>(null);

  const trimmedContext = context.trim();
  const contextError = includeContext ? getContextError(trimmedContext) : null;
  const modelError = getModelError(model);
  const modelInvalid = touched.model ? modelError !== null : false;
  const canStart = (includeContext ? trimmedContext.length > 0 : true) && model !== null;

  const handleStart = async () => {
    setTouched({ context: includeContext, model: true });
    if (contextError !== null || modelError !== null) {
      return;
    }
    setSubmitError(null);
    try {
      await onStart({
        context: includeContext ? trimmedContext : "",
        language,
        model: model ?? "",
        answerLevel: includeContext ? answerLevel : null,
      });
    } catch (error) {
      if (error instanceof HttpRequestError && error.code === "SESSION_ALREADY_ACTIVE") {
        setSubmitError(getT(defaultLocale, "idle.sessionAlreadyActive"));
      } else {
        setSubmitError(getT(defaultLocale, "common.connectionError"));
      }
    }
  };

  return (
    <form
      className="flex flex-col gap-3"
      onSubmit={(event) => {
        event.preventDefault();
        void handleStart();
      }}
    >
      <label className="flex cursor-pointer select-none items-center gap-2">
        <input
          type="checkbox"
          checked={includeContext}
          onChange={(event) => {
            setIncludeContext(event.target.checked);
            // Re-enabling the toggle must not surface a stale "required"
            // error: reset the touched flag so the error only appears
            // after the user interacts with the field again.
            setTouched((prev) => ({ ...prev, context: false }));
            setSubmitError(null);
          }}
          className="peer sr-only"
        />
        <span
          aria-hidden="true"
          className="relative h-5 w-9 shrink-0 rounded-full bg-border transition-colors after:absolute after:left-0.5 after:top-0.5 after:h-4 after:w-4 after:rounded-full after:bg-surface after:transition-transform peer-checked:bg-accent peer-checked:after:translate-x-4 peer-focus-visible:ring-2 peer-focus-visible:ring-accent peer-focus-visible:ring-offset-1"
        />
        <span className="text-body font-medium text-text-primary">
          {getT(defaultLocale, "idle.contextToggleLabel")}
        </span>
      </label>
      {includeContext ? (
        <div className="flex flex-col gap-3">
          <LanguageLevelSelect value={answerLevel} onChange={setAnswerLevel} />
          <ContextEditor
            value={context}
            onChange={(value) => {
              setContext(value);
              setSubmitError(null);
            }}
            onBlur={() => setTouched((prev) => ({ ...prev, context: true }))}
            error={touched.context ? contextError : null}
          />
        </div>
      ) : null}
      <LanguageSelect value={language} onChange={setLanguage} />
      <ModelSelect
        models={models}
        loading={models === null && !modelsError}
        error={modelsError}
        value={model}
        onChange={(value) => {
          setModel(value);
          setSubmitError(null);
        }}
      />
      {modelInvalid ? (
        <span id="model-field-error" role="alert" className="text-transcript text-danger">
          {modelError}
        </span>
      ) : null}
      <HotkeySettings hotkey={hotkey} onChange={onHotkeyChange} />
      {submitError ? (
        <span id="submit-error" role="alert" className="text-transcript text-danger">
          {submitError}
        </span>
      ) : null}
      <button
        type="submit"
        disabled={!canStart}
        className="focus-ring mt-1 inline-flex items-center justify-center gap-2 rounded-lg bg-accent px-4 py-2 text-body font-medium text-white shadow-accent-soft transition-all hover:bg-accent/90 hover:shadow-glow active:brightness-[0.96] disabled:opacity-40 disabled:hover:bg-accent disabled:hover:shadow-accent-soft"
      >
        <svg
          width="14"
          height="14"
          viewBox="0 0 16 16"
          fill="none"
          stroke="currentColor"
          strokeWidth="1.5"
          strokeLinecap="round"
          strokeLinejoin="round"
          aria-hidden="true"
        >
          <path d="M4 3.5l8 4.5-8 4.5z" fill="currentColor" stroke="none" />
        </svg>
        {getT(defaultLocale, "idle.start")}
      </button>
    </form>
  );
}

function getContextError(value: string): string | null {
  if (value.length === 0) {
    return getT(defaultLocale, "idle.errorContextRequired");
  }
  if (value.length > MAX_CONTEXT_LENGTH) {
    return getT(defaultLocale, "idle.errorContextMax", { max: MAX_CONTEXT_LENGTH });
  }
  return null;
}

function getModelError(value: string | null): string | null {
  return value === null ? getT(defaultLocale, "idle.errorModelRequired") : null;
}
