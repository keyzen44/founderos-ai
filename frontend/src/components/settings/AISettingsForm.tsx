import { useEffect, useState, type FormEvent } from "react";

import { aiSettingsApi, type AIProviderName, type AISettingsView } from "../../api/ai";
import { fieldErrorsFrom, type FieldErrors } from "../../lib/formErrors";
import { Alert } from "../ui/Alert";
import { Button } from "../ui/Button";
import { Input, Select } from "../ui/Field";
import { LoadingState } from "../ui/Spinner";
import { ErrorState } from "../ui/States";
import { useToast } from "../ui/Toast";

const PROVIDER_LABELS: Record<string, string> = {
  ollama: "Ollama (local model)",
  bundled: "Bundled model (runs in the app)",
  none: "AI off",
};

/** Model settings. Only the founder can save; everyone else sees them read-only. Never shows secrets. */
export function AISettingsForm({ onSaved }: { onSaved: () => void }) {
  const { notify } = useToast();
  const [saved, setSaved] = useState<AISettingsView | null>(null);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [provider, setProvider] = useState<AIProviderName>("ollama");
  const [model, setModel] = useState("");
  const [baseUrl, setBaseUrl] = useState("");
  const [timeout, setTimeoutSeconds] = useState("60");
  const [errors, setErrors] = useState<FieldErrors>({});
  const [saving, setSaving] = useState(false);

  const applyView = (view: AISettingsView) => {
    setSaved(view);
    setProvider(view.provider);
    setModel(view.model);
    setBaseUrl(view.base_url);
    setTimeoutSeconds(String(view.timeout_seconds));
  };

  useEffect(() => {
    let active = true;
    aiSettingsApi
      .get()
      .then((view) => active && applyView(view))
      .catch((err) => active && setLoadError(fieldErrorsFrom(err).form ?? "Could not load the AI settings."));
    return () => {
      active = false;
    };
  }, []);

  if (loadError) return <ErrorState message={loadError} />;
  if (!saved) return <LoadingState label="Loading model settings" />;

  const submit = async (e: FormEvent<HTMLFormElement>) => {
    e.preventDefault();
    setErrors({});
    setSaving(true);
    try {
      const view = await aiSettingsApi.update({
        provider,
        model: model.trim(),
        base_url: baseUrl.trim(),
        timeout_seconds: Number(timeout),
      });
      applyView(view);
      notify({ tone: "success", title: "AI settings saved", message: "The status above now reflects the new settings." });
      onSaved();
    } catch (err) {
      setErrors(
        fieldErrorsFrom(err, {
          provider: "provider",
          model: "model",
          base_url: "base_url",
          timeout_seconds: "timeout",
        }),
      );
    } finally {
      setSaving(false);
    }
  };

  if (!saved.can_edit) {
    return (
      <div className="flex flex-col gap-2 text-sm text-slate-600 dark:text-slate-300">
        <p>
          Provider: <span className="font-medium">{PROVIDER_LABELS[saved.provider] ?? saved.provider}</span>
          {" · "}Model: <span className="font-medium">{saved.model}</span>
          {" · "}Timeout: <span className="font-medium">{saved.timeout_seconds} s</span>
        </p>
        <p>Only the founder can change these settings.</p>
      </div>
    );
  }

  return (
    <form onSubmit={submit} className="flex flex-col gap-4" noValidate>
      {errors.form && <Alert tone="danger" title="Settings not saved">{errors.form}</Alert>}
      <div className="grid gap-4 sm:grid-cols-2">
        <Select
          label="Provider"
          name="provider"
          value={provider}
          onChange={(e) => setProvider(e.target.value as AIProviderName)}
          error={errors.provider}
          hint="AI off keeps every other feature working."
        >
          {saved.providers.map((p) => (
            <option key={p} value={p}>
              {PROVIDER_LABELS[p] ?? p}
            </option>
          ))}
        </Select>
        <Input
          label="Model name"
          name="model"
          value={model}
          onChange={(e) => setModel(e.target.value)}
          error={errors.model}
          hint="For example llama3.1. The model must be pulled in Ollama first."
          maxLength={100}
        />
        <Input
          label="Ollama address"
          name="base_url"
          value={baseUrl}
          onChange={(e) => setBaseUrl(e.target.value)}
          error={errors.base_url}
          hint="Localhost, a private network address, or a single service name. Public hosts are refused."
        />
        <Input
          label="Timeout (seconds)"
          name="timeout"
          type="number"
          min={5}
          max={300}
          value={timeout}
          onChange={(e) => setTimeoutSeconds(e.target.value)}
          error={errors.timeout}
          hint="Between 5 and 300."
        />
      </div>
      <div>
        <Button type="submit" loading={saving}>
          Save AI settings
        </Button>
      </div>
    </form>
  );
}
