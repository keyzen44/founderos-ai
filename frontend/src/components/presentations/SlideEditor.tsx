import { useEffect, useState } from "react";

import type { Catalogue, Slide, SlideInput } from "../../api/presentations";
import { Button } from "../ui/Button";
import { Input, Select, Textarea } from "../ui/Field";
import { draftFromSlide, slideInputFromDraft, type SlideDraft } from "./slideText";

interface SlideEditorProps {
  slide: Slide;
  catalogue: Catalogue;
  saving: boolean;
  onSave: (input: SlideInput) => void;
}

/** Edits one slide. Only the fields that suit the slide type are shown. */
export function SlideEditor({ slide, catalogue, saving, onSave }: SlideEditorProps) {
  const [draft, setDraft] = useState<SlideDraft>(() => draftFromSlide(slide));
  const [chartError, setChartError] = useState<string | null>(null);

  useEffect(() => {
    setDraft(draftFromSlide(slide));
    setChartError(null);
  }, [slide]);

  const set = (key: keyof SlideDraft) => (e: { target: { value: string } }) => setDraft((d) => ({ ...d, [key]: e.target.value }));
  const kind = draft.kind;
  const showBullets = ["content", "findings", "recommendations", "conclusion", "agenda"].includes(kind);
  const showBody = ["title", "content", "findings", "conclusion"].includes(kind);

  return (
    <form
      className="flex flex-col gap-4"
      onSubmit={(e) => {
        e.preventDefault();
        const input = slideInputFromDraft(draft);
        if (input.chart?.values?.some((v) => Number.isNaN(v))) {
          setChartError("Each chart row needs a number after the |, for example: Travel | 300");
          return;
        }
        setChartError(null);
        onSave(input);
      }}
      aria-label="Edit slide"
    >
      <Select label="Slide type" name="kind" value={kind} onChange={set("kind")}>
        {catalogue.kinds.map((k) => (
          <option key={k.key} value={k.key}>{k.label}</option>
        ))}
      </Select>
      <Input
        label="Slide title"
        name="title"
        value={draft.title}
        onChange={set("title")}
        maxLength={200}
        hint={kind === "agenda" ? "Leave the agenda list empty to fill it from your slide titles." : undefined}
      />
      {showBody && <Textarea label="Text" name="body" value={draft.body} onChange={set("body")} rows={3} maxLength={2000} />}
      {showBullets && (
        <Textarea
          label={kind === "agenda" ? "Agenda items (optional)" : "Bullets"}
          name="bullets"
          value={draft.bullets}
          onChange={set("bullets")}
          rows={5}
          hint="One bullet per line. Up to 12 bullets, 300 characters each."
        />
      )}
      {kind === "table" && (
        <>
          <Input label="Column headers" name="table_headers" value={draft.tableHeaders} onChange={set("tableHeaders")} hint="Separate columns with |. Up to 6 columns." />
          <Textarea label="Rows" name="table_rows" value={draft.tableRows} onChange={set("tableRows")} rows={5} hint="One row per line, cells separated by |. Up to 10 rows." />
        </>
      )}
      {kind === "chart" && (
        <>
          <Input label="Chart title" name="chart_title" value={draft.chartTitle} onChange={set("chartTitle")} maxLength={120} />
          <Textarea
            label="Data"
            name="chart_rows"
            value={draft.chartRows}
            onChange={set("chartRows")}
            rows={5}
            hint="One point per line: label | number. Enter only figures you have. Up to 10 points."
            error={chartError}
          />
        </>
      )}
      <div className="flex justify-end">
        <Button type="submit" loading={saving}>Save slide</Button>
      </div>
    </form>
  );
}
