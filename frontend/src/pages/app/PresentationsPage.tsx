import { useEffect, useState, type FormEvent } from "react";

import {
  presentationsApi,
  type Catalogue,
  type Deck,
  type DeckSummary,
  type DeckTheme,
  type SlideInput,
  type SlideKind,
} from "../../api/presentations";
import { SlideEditor } from "../../components/presentations/SlideEditor";
import { SlidePreview } from "../../components/presentations/SlidePreview";
import { PageHeader } from "../../components/shared/PageHeader";
import { Alert } from "../../components/ui/Alert";
import { Badge } from "../../components/ui/Badge";
import { Button, buttonClasses } from "../../components/ui/Button";
import { Card } from "../../components/ui/Card";
import { ConfirmDialog } from "../../components/ui/ConfirmDialog";
import { Input, Select } from "../../components/ui/Field";
import { Modal } from "../../components/ui/Modal";
import { EmptyState, ErrorState } from "../../components/ui/States";
import { LoadingState } from "../../components/ui/Spinner";
import { useToast } from "../../components/ui/Toast";
import { useAuth } from "../../lib/AuthContext";
import { cn } from "../../lib/cn";
import { describeError } from "../../lib/formErrors";

export default function PresentationsPage() {
  const { hasPermission } = useAuth();
  const canUse = hasPermission("presentations:manage");
  const { notify } = useToast();

  const [catalogue, setCatalogue] = useState<Catalogue | null>(null);
  const [decks, setDecks] = useState<DeckSummary[] | null>(null);
  const [listError, setListError] = useState<string | null>(null);
  const [selectedId, setSelectedId] = useState<number | null>(null);
  const [deck, setDeck] = useState<Deck | null>(null);
  const [deckError, setDeckError] = useState<string | null>(null);
  const [selectedSlideId, setSelectedSlideId] = useState<number | null>(null);
  const [busy, setBusy] = useState(false);
  const [creating, setCreating] = useState(false);
  const [newTitleError, setNewTitleError] = useState<string | null>(null);
  const [confirmDelete, setConfirmDelete] = useState<"deck" | number | null>(null);
  const [newKind, setNewKind] = useState<SlideKind>("content");
  const [deckDraft, setDeckDraft] = useState({ title: "", subtitle: "", theme: "ink" as DeckTheme });
  const [reloadKey, setReloadKey] = useState(0);
  const refreshList = () => setReloadKey((k) => k + 1);

  useEffect(() => {
    if (!canUse) return;
    let active = true;
    presentationsApi
      .catalogue()
      .then((c) => active && setCatalogue(c))
      .catch((err) => active && setListError(describeError(err)));
    presentationsApi
      .list()
      .then((items) => active && setDecks(items))
      .catch((err) => active && setListError(describeError(err)));
    return () => {
      active = false;
    };
  }, [canUse, reloadKey]);

  useEffect(() => {
    if (selectedId === null) {
      setDeck(null);
      return;
    }
    let active = true;
    setDeckError(null);
    presentationsApi
      .get(selectedId)
      .then((d) => {
        if (!active) return;
        setDeck(d);
        setDeckDraft({ title: d.title, subtitle: d.subtitle, theme: d.theme });
        setSelectedSlideId((cur) => (cur && d.slides.some((s) => s.id === cur) ? cur : d.slides[0]?.id ?? null));
      })
      .catch((err) => active && setDeckError(describeError(err)));
    return () => {
      active = false;
    };
  }, [selectedId]);

  if (!canUse) {
    return (
      <>
        <PageHeader eyebrow="Presentations" title="Presentations" />
        <Alert tone="info" title="Presentations are not available for your role">Ask the founder or an executive assistant to build the deck.</Alert>
      </>
    );
  }

  const run = async (work: () => Promise<Deck | void>, success?: string) => {
    setBusy(true);
    try {
      const updated = await work();
      if (updated) setDeck(updated);
      if (success) notify({ tone: "success", title: success });
    } catch (err) {
      notify({ tone: "danger", title: "Could not save", message: describeError(err) });
    } finally {
      setBusy(false);
    }
  };

  const createDeck = async (e: FormEvent) => {
    e.preventDefault();
    if (!deckDraft.title.trim()) {
      setNewTitleError("Give the presentation a title.");
      return;
    }
    setBusy(true);
    try {
      const created = await presentationsApi.create({ title: deckDraft.title.trim(), subtitle: deckDraft.subtitle.trim(), theme: deckDraft.theme });
      setCreating(false);
      setDeckDraft({ title: "", subtitle: "", theme: "ink" });
      refreshList();
      setSelectedId(created.id);
      setDeck(created);
      setSelectedSlideId(created.slides[0]?.id ?? null);
      notify({ tone: "success", title: "Presentation created" });
    } catch (err) {
      notify({ tone: "danger", title: "Could not create the presentation", message: describeError(err) });
    } finally {
      setBusy(false);
    }
  };

  const selectedSlide = deck?.slides.find((s) => s.id === selectedSlideId) ?? deck?.slides[0] ?? null;

  return (
    <>
      <PageHeader
        eyebrow="Presentations"
        title="Presentations"
        description="Build editable slides from your own points. Nothing is invented: charts and tables show only the figures you enter."
        actions={<Button onClick={() => setCreating(true)}>New presentation</Button>}
      />

      {listError && <ErrorState message={listError} onRetry={refreshList} />}

      <div className="grid gap-6 lg:grid-cols-[18rem_minmax(0,1fr)]">
        <Card title="Your decks" bodyClassName="p-2">
          {decks === null && !listError ? (
            <LoadingState label="Loading presentations" />
          ) : decks && decks.length === 0 ? (
            <EmptyState title="No presentations yet" description="Create one to start with a title slide." action={<Button variant="secondary" onClick={() => setCreating(true)}>New presentation</Button>} />
          ) : (
            <ul className="flex flex-col gap-1" aria-label="Presentations">
              {(decks ?? []).map((d) => (
                <li key={d.id}>
                  <button
                    type="button"
                    aria-current={selectedId === d.id ? "true" : undefined}
                    onClick={() => setSelectedId(d.id)}
                    className={cn(
                      "w-full rounded-lg px-3 py-2 text-left transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500",
                      selectedId === d.id ? "bg-indigo-50 dark:bg-indigo-500/15" : "hover:bg-slate-100 dark:hover:bg-slate-800",
                    )}
                  >
                    <span className="block truncate text-sm font-medium text-slate-800 dark:text-slate-100">{d.title}</span>
                    <span className="block text-xs text-slate-600">{d.slide_count} slides · {d.theme_label}</span>
                  </button>
                </li>
              ))}
            </ul>
          )}
        </Card>

        <div className="flex min-w-0 flex-col gap-6">
          {deckError && <ErrorState message={deckError} />}
          {selectedId === null && !deckError && decks && decks.length > 0 && (
            <EmptyState title="Choose a presentation" description="Select a deck on the left to edit its slides." />
          )}
          {selectedId !== null && !deck && !deckError && <LoadingState label="Loading presentation" />}

          {deck && catalogue && (
            <>
              <Card
                title="Details"
                actions={
                  <div className="flex flex-wrap gap-2">
                    <a href={presentationsApi.exportUrl(deck.id)} download className={buttonClasses({ variant: "secondary", size: "sm" })}>
                      Export PPTX
                    </a>
                    <Button variant="danger" size="sm" onClick={() => setConfirmDelete("deck")}>Delete deck</Button>
                  </div>
                }
              >
                <form
                  className="grid gap-4 sm:grid-cols-2"
                  onSubmit={(e) => {
                    e.preventDefault();
                    void run(() => presentationsApi.update(deck.id, deckDraft).then((d) => { refreshList(); return d; }), "Details saved");
                  }}
                >
                  <Input label="Title" name="deck_title" value={deckDraft.title} onChange={(e) => setDeckDraft({ ...deckDraft, title: e.target.value })} maxLength={200} required />
                  <Input label="Subtitle" name="deck_subtitle" value={deckDraft.subtitle} onChange={(e) => setDeckDraft({ ...deckDraft, subtitle: e.target.value })} maxLength={200} />
                  <Select label="Theme" name="deck_theme" value={deckDraft.theme} onChange={(e) => setDeckDraft({ ...deckDraft, theme: e.target.value as DeckTheme })}>
                    {catalogue.themes.map((t) => <option key={t.key} value={t.key}>{t.label}</option>)}
                  </Select>
                  <div className="flex items-end justify-end">
                    <Button type="submit" variant="secondary" loading={busy}>Save details</Button>
                  </div>
                </form>
              </Card>

              <div className="grid gap-6 xl:grid-cols-[minmax(0,1fr)_minmax(0,1.2fr)]">
                <Card
                  title={`Slides (${deck.slides.length})`}
                  description="Reorder with the arrows. The agenda fills in from your slide titles."
                  actions={
                    <div className="flex items-center gap-2">
                      <Select label="New slide type" name="new_kind" value={newKind} onChange={(e) => setNewKind(e.target.value as SlideKind)} containerClassName="w-40">
                        {catalogue.kinds.map((k) => <option key={k.key} value={k.key}>{k.label}</option>)}
                      </Select>
                      <Button
                        size="sm"
                        disabled={deck.slides.length >= 40}
                        onClick={() =>
                          void run(async () => {
                            const updated = await presentationsApi.addSlide(deck.id, { kind: newKind });
                            const added = updated.slides[updated.slides.length - 1];
                            setSelectedSlideId(added?.id ?? null);
                            return updated;
                          }, "Slide added")
                        }
                      >
                        Add slide
                      </Button>
                    </div>
                  }
                >
                  <ol className="flex flex-col gap-2" aria-label="Slides">
                    {deck.slides.map((s, index) => (
                      <li
                        key={s.id}
                        className={cn(
                          "flex items-center gap-2 rounded-lg border p-2",
                          selectedSlide?.id === s.id ? "border-indigo-400 bg-indigo-50/60 dark:border-indigo-500 dark:bg-indigo-500/10" : "border-slate-200 dark:border-slate-800",
                        )}
                      >
                        <button
                          type="button"
                          onClick={() => setSelectedSlideId(s.id)}
                          aria-current={selectedSlide?.id === s.id ? "true" : undefined}
                          className="flex min-w-0 flex-1 items-center gap-3 rounded text-left focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500"
                        >
                          <span className="w-6 text-right text-xs tabular-nums text-slate-500">{index + 1}</span>
                          <span className="min-w-0 flex-1">
                            <span className="block truncate text-sm font-medium text-slate-800 dark:text-slate-100">{s.title || s.kind_label}</span>
                            <span className="block text-xs text-slate-500">{s.kind_label}</span>
                          </span>
                          {s.warnings.length > 0 && <Badge tone="warning">Check</Badge>}
                        </button>
                        <Button variant="ghost" size="sm" aria-label={`Move slide ${index + 1} up`} disabled={index === 0 || busy} onClick={() => void run(() => presentationsApi.moveSlide(deck.id, s.id, "up"))}>↑</Button>
                        <Button variant="ghost" size="sm" aria-label={`Move slide ${index + 1} down`} disabled={index === deck.slides.length - 1 || busy} onClick={() => void run(() => presentationsApi.moveSlide(deck.id, s.id, "down"))}>↓</Button>
                        <Button variant="ghost" size="sm" aria-label={`Delete slide ${index + 1}`} disabled={deck.slides.length <= 1 || busy} onClick={() => setConfirmDelete(s.id)}>Delete</Button>
                      </li>
                    ))}
                  </ol>
                </Card>

                {selectedSlide && (
                  <Card title={`Slide ${selectedSlide.position + 1}: ${selectedSlide.kind_label}`}>
                    <div className="flex flex-col gap-6">
                      <SlidePreview slide={selectedSlide} theme={deck.theme} total={deck.slides.length} />
                      <SlideEditor
                        key={selectedSlide.id}
                        slide={selectedSlide}
                        catalogue={catalogue}
                        saving={busy}
                        onSave={(input: SlideInput) =>
                          void run(() => presentationsApi.updateSlide(deck.id, selectedSlide.id, input), "Slide saved")
                        }
                      />
                    </div>
                  </Card>
                )}
              </div>
            </>
          )}
        </div>
      </div>

      <Modal
        open={creating}
        onClose={() => setCreating(false)}
        title="New presentation"
        description="Starts with a title slide. Add the rest of the slides yourself."
        footer={
          <div className="flex justify-end gap-2">
            <Button variant="ghost" onClick={() => setCreating(false)}>Cancel</Button>
            <Button type="submit" form="new-deck-form" loading={busy}>Create</Button>
          </div>
        }
      >
        <form id="new-deck-form" className="flex flex-col gap-4" onSubmit={createDeck} noValidate>
          <Input label="Title" name="new_title" value={deckDraft.title} onChange={(e) => { setDeckDraft({ ...deckDraft, title: e.target.value }); setNewTitleError(null); }} maxLength={200} required error={newTitleError} />
          <Input label="Subtitle" name="new_subtitle" value={deckDraft.subtitle} onChange={(e) => setDeckDraft({ ...deckDraft, subtitle: e.target.value })} maxLength={200} />
          <Select label="Theme" name="new_theme" value={deckDraft.theme} onChange={(e) => setDeckDraft({ ...deckDraft, theme: e.target.value as DeckTheme })}>
            {(catalogue?.themes ?? [{ key: "ink", label: "Ink" }]).map((t) => <option key={t.key} value={t.key}>{t.label}</option>)}
          </Select>
        </form>
      </Modal>

      <ConfirmDialog
        open={confirmDelete !== null}
        title={confirmDelete === "deck" ? "Delete this presentation?" : "Delete this slide?"}
        message={confirmDelete === "deck" ? "The deck is removed from your list. Export it first if you need a copy." : "This slide will be removed from the deck."}
        confirmLabel="Delete"
        tone="danger"
        loading={busy}
        onCancel={() => setConfirmDelete(null)}
        onConfirm={() => {
          const target = confirmDelete;
          if (!deck || target === null) return;
          setConfirmDelete(null);
          if (target === "deck") {
            void presentationsApi
              .remove(deck.id)
              .then(() => {
                setSelectedId(null);
                setDeck(null);
                refreshList();
                notify({ tone: "success", title: "Presentation deleted" });
              })
              .catch((err) => notify({ tone: "danger", title: "Could not delete", message: describeError(err) }));
          } else {
            void run(() => presentationsApi.removeSlide(deck.id, target), "Slide deleted");
          }
        }}
      />
    </>
  );
}
