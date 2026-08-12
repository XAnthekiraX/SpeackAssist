import type { ModelInfo } from "../../domain/types";
import { defaultLocale, getT } from "../../i18n";

interface ModelSelectProps {
    models: ModelInfo[] | null;
    loading?: boolean;
    error?: boolean;
    value: string | null;
    onChange: (value: string | null) => void;
}

export function ModelSelect({ models, loading, error, value, onChange }: ModelSelectProps) {
    const hasValues = models !== null && models.length > 0;
    const isEmpty = models !== null && models.length === 0;
    return (
        <div className="flex flex-col gap-1">
            <label htmlFor="model-field" className="text-body font-medium text-text-primary">
                {getT(defaultLocale, "idle.modelLabel")}
            </label>
            {loading ? (
                <span className="text-body text-text-secondary">{getT(defaultLocale, "idle.modelsLoading")}</span>
            ) : error ? (
                <span role="alert" className="text-body text-danger">
                    {getT(defaultLocale, "idle.modelsError")}
                </span>
            ) : (
                <select
                    id="model-field"
                    value={value ?? ""}
                    onChange={event => onChange(event.target.value || null)}
                    disabled={!hasValues}
                    className="focus-ring rounded-lg border border-border bg-surface px-3 py-2 text-body text-text-primary disabled:opacity-60"
                >
                    <option value="" disabled>
                        {isEmpty ? getT(defaultLocale, "idle.modelsEmpty") : getT(defaultLocale, "idle.modelLabel")}
                    </option>
                    {models?.map(model => (
                        <option key={model.name} value={model.name}>
                            {model.name} ({formatMb(model.sizeBytes)})
                        </option>
                    ))}
                </select>
            )}
        </div>
    );
}

function formatMb(sizeBytes: number): string {
    const size = (sizeBytes / (1024 * 1024)).toFixed(1);
    return getT(defaultLocale, "common.mbFormat", { size });
}
