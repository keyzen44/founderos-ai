import { useEffect, useState, type FormEvent } from "react";

import { emailsApi, type EmailCatalogue, type EmailKind, type EmailTone } from "../../api/emails";
import { describeError, fieldErrorsFrom, type FieldErrors } from "../../lib/formErrors";
import { Alert } from "../ui/Alert";
import { Button } from "../ui/Button";
import { Input, Select } from "../ui/Field";
import { Modal } from "../ui/Modal";
import { LoadingState } from "../ui/Spinner";

const TONE_HINTS: Record<EmailTone, string> = {
  formal: "Dear …, Yours sincerely",
  friendly: "Hi …, Best",
  concise: "Short greeting and thanks",
  warm: "Warm greeting and closing",
  direct: "Plain greeting, no preamble",
  persuasive: "Makes the value explicit",
};

interface Props {
  open: boolean;
  onClose: () => void;
  onCreated: (id: number) => void;
}

export function NewDraftDialog({ open, onClose, onCreated }: Props) {
  const [catalogue, setCatalogue] = useState<EmailCatalogue | null>(null);
  const [kind, setKind] = useState<EmailKind>("follow_up");
  const [tone, setTone] = useState<EmailTone>("formal");
  const [recipient, setRecipient] = useState("");
  const [fields, setFields] = useState<Record<string, string>>({});
  const [errors, setErrors] = useState<FieldErrors>({});
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    if (!open || catalogue) return;
    emailsApi.catalogue().then(setCatalogue).catch((err) => setErrors({ form: describeError(err) }));
  }, [open, catalogue]);

  const required = catalogue?.kinds.find((k) => k.key === kind)?.required ?? [];

  async function submit(e: FormEvent) {
    e.preventDefault();
    // Check required fields in the browser first, the same way the server does.
    const missing = required.filter((key) => !(fields[key] ?? "").trim());
    if (missing.length > 0) {
      setErrors(Object.fromEntries(missing.map((key) => [key, `${catalogue?.field_labels[key] ?? key} is required.`])));
      return;
    }
    setSaving(true);
    setErrors({});
    try {
      const draft = await emailsApi.create({ kind, tone, recipient: recipient.trim(), fields });
      onCreated(draft.id);
      setFields({});
      setRecipient("");
      onClose();
    } catch (err) {
      setErrors(fieldErrorsFrom(err, { recipient: "recipient", ...Object.fromEntries(required.map((key) => [key, key])) }));
    } finally {
      setSaving(false);
    }
  }

  return (
    <Modal
      open={open}
      onClose={onClose}
      title="New email draft"
      description="Fill in the facts. The draft is built from fixed templates, and nothing is sent."
      size="lg"
      footer={
        <>
          <Button variant="secondary" onClick={onClose}>Cancel</Button>
          <Button type="submit" form="new-draft-form" loading={saving} disabled={!catalogue}>Create draft</Button>
        </>
      }
    >
      {!catalogue ? (
        <LoadingState label="Loading email types…" />
      ) : (
        <form id="new-draft-form" onSubmit={submit} className="flex flex-col gap-4" noValidate>
          {errors.form && <Alert tone="danger" title="Could not create the draft">{errors.form}</Alert>}
          <div className="grid gap-4 sm:grid-cols-2">
            <Select label="Email type" name="kind" value={kind} onChange={(e) => { setKind(e.target.value as EmailKind); setFields({}); }}>
              {catalogue.kinds.map((k) => <option key={k.key} value={k.key}>{k.label}</option>)}
            </Select>
            <Select label="Tone" name="tone" value={tone} onChange={(e) => setTone(e.target.value as EmailTone)} hint={TONE_HINTS[tone]}>
              {catalogue.tones.map((t) => <option key={t} value={t}>{t.charAt(0).toUpperCase() + t.slice(1)}</option>)}
            </Select>
          </div>
          <Input label="Recipient email" name="recipient" type="email" value={recipient} onChange={(e) => setRecipient(e.target.value)} maxLength={254} hint="Optional now. Required before you record approval." error={errors.recipient} />
          {required.map((key) => (
            <Input
              key={key}
              label={catalogue.field_labels[key] ?? key}
              name={key}
              value={fields[key] ?? ""}
              onChange={(e) => setFields((f) => ({ ...f, [key]: e.target.value }))}
              maxLength={500}
              required
              error={errors[key]}
            />
          ))}
        </form>
      )}
    </Modal>
  );
}
