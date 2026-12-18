import { useEffect, useRef, useState } from "react";
import { Navigate, useNavigate, useParams, useSearchParams } from "react-router-dom";
import { useAuth } from "@clerk/react";
import { draftStore, useHostApi } from "@/lib/host";
import { Loader2 } from "lucide-react";
import { errorText } from "@/lib/api";
import { FailNote } from "@/components/FailNote";
import { formatWhen } from "@/lib/format";
import { useLook, useLookStyle, useServerLayout } from "@/lib/queries";
import { useParty } from "@/lib/useParty";
import { toast } from "sonner";
import { useQueryClient } from "@tanstack/react-query";
import { useTextMove } from "@/lib/useTextMove";
import { WhereField } from "@/components/maps/WhereField";
import { WhenPicker } from "@/components/maker/WhenPicker";
import { inspoStore } from "@/lib/inspoStore";
import { RefStrip } from "@/components/inspo/RefStrip";
import { HIDDEN_WHERE, SAMPLE } from "@/config/occasions";
import { MAKER } from "@/constants/testIds";
import { MakerTop } from "@/components/maker/MakerTop";
import { Field } from "@/components/maker/Field";
import { BringList, BRING_MAX, mergeItems } from "@/components/maker/BringList";
import { BirthdayFields, birthdayHeading } from "@/components/maker/BirthdayFields";
import { FamiliesField, WeddingEvents, WeddingNames, eventsReady, resolveEvents, splitNames } from "@/components/maker/WeddingFields";
import { WEDDINGS, weddingExtras } from "@/lib/wedding";
import { PlusLimit } from "@/components/maker/PlusLimit";
import { ToneWriter } from "@/components/maker/ToneWriter";
import { SongField } from "@/components/maker/SongField";
import { StyleControls } from "@/components/maker/StyleControls";
import { earlyFields } from "@/lib/earlyFields";
import { applyStyle, defaultPick, effective, readSpot, stylePayload } from "@/lib/style";
import { ArtFrame } from "@/components/invite/ArtFrame";
import { InviteText, useFontsTick } from "@/components/invite/InviteText";
import { Dialog, DialogContent, DialogTitle, DialogTrigger } from "@/components/ui/dialog";

const EMPTY = { title: "", line: "", when: "", where: "", area: "", place: null, dress_code: "", bring: [], bring_none: false, carry: [], plus_ones_max: null,
  turning: null, show_age: true, gifts: "", events: [], registry_url: "", hotel_url: "", meals: [], bride_family: "", groom_family: "" };
const LINK = /^https:\/\/\S+$/;
const linkOk = (v) => !v || LINK.test(v.trim());
// a wedding's main date and place (for the card and the share image) come from the wedding itself, else the first event
const withMainEvent = (f) => {
  if (!f.events.length) return f;
  const events = resolveEvents(f.events, f).map(({ src, auto, ...e }) => e);
  const main = events.find((e) => e.key === "wedding") || events[0];
  return { ...f, events, when: main.when, where: main.where, area: main.area, place: main.place };
};

const TextInput = ({ id, value, onChange, testId, ...rest }) => (
  <input id={id} className="ink-input" value={value} onChange={(e) => onChange(e.target.value)} data-testid={testId} {...rest} />
);

const Counted = ({ value, max, testId, ...rest }) => (
  <div className="counted">
    <TextInput value={value} maxLength={max} testId={testId} {...rest} />
    <span className={`char-count mono-label ${value.length >= max ? "is-full" : ""}`} aria-live="polite" data-testid={`${testId}-count`}>{value.length}/{max}</span>
  </div>
);

const previewContent = (raw, occasion) => { const fields = withMainEvent(raw); return ({
  ...weddingExtras(occasion, fields),
  title: fields.title ? birthdayHeading(fields) : WEDDINGS.includes(occasion) ? "Bride & Groom" : occasion === "birthday" ? SAMPLE.birthday.title : "Your party name", line: fields.line,
  when: formatWhen(fields.when) || (occasion === "birthday" ? SAMPLE.birthday.when : "the day · the time"), where: fields.where ? HIDDEN_WHERE : "",
}); };

const PreviewArt = ({ template, variant, fields, layout, local, occasion }) => (
  <ArtFrame template={template}>
    {(layout || local) && <InviteText template={template} variantIndex={variant} content={previewContent(fields, occasion)} layout={layout} />}
  </ArtFrame>
);

// Small and sticky on phones; tap opens it full size.
const Preview = (props) => (
  <Dialog>
    <DialogTrigger asChild>
      <button type="button" className="editor-preview" aria-label="See the invite preview full size" data-testid={MAKER.preview}>
        <PreviewArt {...props} />
      </button>
    </DialogTrigger>
    <DialogContent className="preview-dialog" data-testid={MAKER.previewFull}>
      <DialogTitle className="sr-only">Invite preview</DialogTitle>
      <PreviewArt {...props} />
    </DialogContent>
  </Dialog>
);

// an existing invite, opened again for editing: its fields, song and text style as the host left them
const EDIT = (id) => `kk_edit_${id}`;
const fromInvite = (inv, templateId, fromPicker) => {
  const st = inv.style_in;
  const savedPick = inv.template_id === templateId && st && st.x != null ? { pairing: st.pairing, x: st.x, y: st.y, panel: st.panel, panelByHost: st.panel, colour: st.colour } : null;
  // changes made before the host went to pick another look, only on the way back from the look picker
  const kept = fromPicker ? sessionStorage.getItem(EDIT(inv.id)) : null;
  if (!fromPicker) sessionStorage.removeItem(EDIT(inv.id));
  if (kept) return { ...JSON.parse(kept), pick: savedPick };
  const s = inv.song;
  return {
    fields: { ...EMPTY, ...inv.fields, registry_url: inv.fields.registry_url || "", hotel_url: inv.fields.hotel_url || "" },
    song: s?.url || "",
    clip: s?.provider === "youtube" ? { start: s.start || 0, length: Math.max(5, (s.end || 30) - (s.start || 0)), autoplay: false } : { start: s?.start || 0, length: 30, autoplay: false },
    songMeta: { title: s?.show_title || "", by: s?.show_by || "", year: s?.year || "" },
    pick: savedPick,
  };
};

export default function EditorPage() {
  const { templateId } = useParams();
  const [params] = useSearchParams();
  const editId = params.get("edit");
  const { isSignedIn, isLoaded } = useAuth();
  const { data, isError } = useParty(editId && isSignedIn ? editId : null);
  const [initial] = useState(() => ({}));  // worked out once per opening, so a background refresh never resets the form
  if (!editId) return <EditorForm />;
  if (isLoaded && !isSignedIn) return <Navigate to={`/sign-in?next=${encodeURIComponent(window.location.pathname + window.location.search)}`} replace />;
  if (isError) return <Navigate to="/parties" replace />;
  if (!data) return <main className="maker"><MakerTop /><p className="mono-label">loading your invite…</p></main>;
  initial[templateId] ||= fromInvite(data.invite, templateId, params.get("from") === "look");
  return <EditorForm key={templateId} editId={editId} initial={initial[templateId]} />;
}

function EditorForm({ editId, initial }) {
  const { occasion, templateId } = useParams();
  const navigate = useNavigate();
  const custom = templateId.startsWith("cx-");
  // any look by id: presets of every theme and kind, and the host's own
  const { data: look, isLoading, isError: lookMissing } = useLook(templateId);
  const [params] = useSearchParams();
  const [draft] = useState(() => initial || (params.get("resume") ? draftStore.load(templateId) : null));
  const [fields, setFields] = useState(() => draft?.fields || (custom ? { ...EMPTY, ...earlyFields.get() } : EMPTY));
  const [step, setStep] = useState(draft ? "details" : "style");
  const [pick, setPick] = useState(draft?.pick || null);
  const { isSignedIn, isLoaded } = useAuth();
  const hostApi = useHostApi();
  const queryClient = useQueryClient();
  const { data: meta } = useLookStyle(templateId);
  useFontsTick();
  useEffect(() => { if (meta && !pick) setPick(defaultPick(meta)); }, [meta, pick]);
  const { root, move } = useTextMove(meta, pick, setPick);
  const base = lookMissing ? null : look;
  // one reading per slider position, worked out here: the preview draws the same thing while dragging and after
  const spot = base && meta?.reading ? readSpot(base, meta, pick, previewContent(fields, occasion)) : null;
  const shown = spot ? effective(pick, spot) : null;
  const ready_ = !!shown?.colour;
  const [song, setSong] = useState(draft?.song || "");
  const [songOk, setSongOk] = useState(true);
  const [clip, setClip] = useState(draft?.clip || { start: 0, length: 30, autoplay: false });
  const [songMeta, setSongMeta] = useState(draft?.songMeta || { title: "", by: "", year: "" });
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const set = (k) => (v) => setFields((f) => ({ ...f, [k]: v }));
  const drafts = useRef({});
  // text typed into a list box but never added still counts when the host moves on
  const withDrafts = (f) => {
    const out = { ...f };
    for (const [kind, text] of Object.entries(drafts.current)) {
      if (text?.trim()) { out[kind] = mergeItems(out[kind] || [], text, BRING_MAX[kind]); if (kind === "bring") out.bring_none = false; }
    }
    drafts.current = {};
    return out;
  };
  const resumed = useRef(false);
  useEffect(() => {
    if (!editId && draft && isLoaded && isSignedIn && ready_ && !resumed.current) { resumed.current = true; create(); }
  }); // eslint-disable-line react-hooks/exhaustive-deps
  const serverLayout = useServerLayout(ready_ && step !== "style" ? { template_id: templateId, style: stylePayload(pick, spot), ...previewContent(fields, occasion) } : null);

  if (isLoading) return <main className="maker"><MakerTop /><p className="mono-label">loading…</p></main>;
  if (!base) return <Navigate to={`/make/${occasion}`} replace />;
  const template = applyStyle(base, meta, pick, spot);
  const layout = step === "style" ? null : serverLayout;  // the style step draws its own layout, the same one during a drag

  const birthday = occasion === "birthday";
  const wedding = occasion === "indian_wedding";
  const usWedding = occasion === "us_wedding";
  const nameLabel = birthday ? "whose birthday" : wedding || usWedding ? "the bride's and groom's names" : "party name";
  const named = wedding || usWedding ? splitNames(fields.title).every((n) => n.trim()) : !!fields.title.trim();
  const basicsDone = wedding ? named && eventsReady(fields.events, fields) : named && fields.when && fields.where.trim();
  const linksOk = linkOk(fields.registry_url) && linkOk(fields.hotel_url);
  const ready = basicsDone && songOk !== false && linksOk;
  const hint = !linksOk ? "links need to start with https://" : !basicsDone ? (wedding ? "the bride's and groom's names, the main venue and, for each event switched on, when and where are needed" : `${nameLabel}, when and where are needed`)
    : songOk === false ? "the song link doesn't work. fix it or clear the field to continue" : null;
  const fieldsNow = fields;
  function create() {
    const fields = withDrafts(fieldsNow);
    setFields(fields);
    if (!isSignedIn) {
      draftStore.save(templateId, { fields, pick, song, clip, songMeta });
      navigate(`/sign-in?next=${encodeURIComponent(`/make/${occasion}/${templateId}?resume=1`)}`);
      return;
    }
    send(fields);
  }
  async function send(fields = fieldsNow) {
    setBusy(true); setError("");
    try {
      const inspoToken = custom && !editId ? inspoStore.getSession()?.token : null;
      const { data: inv } = await hostApi(editId ? "put" : "post", editId ? `/invites/${editId}` : "/invites", { data: { template_id: templateId, style: stylePayload(pick, spot), fields: { ...(wedding ? withMainEvent(fields) : fields), registry_url: fields.registry_url?.trim() || null, hotel_url: fields.hotel_url?.trim() || null }, song_url: song.trim() || null, song_clip: song.trim() ? clip : null, song_title: song.trim() ? songMeta.title : null, song_by: song.trim() ? songMeta.by : null, song_year: song.trim() ? (songMeta.year || "") : null, inspo_token: inspoToken } });
      if (editId) {
        sessionStorage.removeItem(EDIT(editId));
        await Promise.all([queryClient.invalidateQueries({ queryKey: ["party", editId] }), queryClient.invalidateQueries({ queryKey: ["parties"] })]);
        toast.success(inv.moved ? "saved. guests who gave an email hear about the new date or place" : "changes saved");
        navigate(`/parties/${editId}`, { replace: true });
        return;
      }
      if (custom) inspoStore.clear();
      earlyFields.clear();
      draftStore.clear(templateId);
      navigate(`/parties/${inv.id}/out`, { replace: true });
    } catch (e) { setError(errorText(e)); setBusy(false); }
  }

  return (
    <main className="maker maker-wide fade-in">
      <MakerTop back={editId ? `/parties/${editId}` : `/make/${occasion}`} />
      <h1 className="headline">{step === "style" ? <>Style your <em>text</em></> : editId ? <>Edit your <em>invite</em></> : <>Make it <em>yours</em></>}</h1>
      <div className="editor" ref={root}>
        <div className="editor-left">
          <Preview template={template} variant={0} fields={fields} layout={layout} local={step === "style" && !!spot} occasion={occasion} />
          <div className="editor-side">
            {step === "details" && (
              <button type="button" className="pill" onClick={() => { setFields(withDrafts(fields)); setStep("style"); }} data-testid={MAKER.editStyle}>change text style</button>
            )}
            {step === "details" && editId && (
              <button type="button" className="pill" data-testid="edit-change-look"
                onClick={() => { sessionStorage.setItem(EDIT(editId), JSON.stringify({ fields: withDrafts(fields), song, clip, songMeta })); navigate(`/make/${occasion}?edit=${editId}`); }}>change look</button>
            )}
            <p className="field-hint preview-hint">tap the preview to see it full size</p>
          </div>
        </div>
        {step === "style" ? (
          <div className="editor-fields style-step" data-testid={MAKER.styleStep}>
            {custom && <RefStrip label="your inspiration, only you see this" />}
            {wedding || usWedding ? <WeddingNames title={fields.title} onChange={set("title")} /> : (
              <Field label={nameLabel} htmlFor="f-title">
                <Counted id="f-title" value={fields.title} onChange={set("title")} max={40} placeholder={birthday ? "Riya" : "Rooftop Riot"} testId={MAKER.title} />
              </Field>
            )}
            {meta && ready_ && move ? <StyleControls meta={meta} pick={shown} setPick={setPick} spot={spot} name={previewContent(fields, occasion).title} move={move} occasion={occasion} />
              : <p className="mono-label">reading the artwork…</p>}
            <button type="button" className="pill pill-ink pill-big" disabled={!named || !ready_}
              onClick={() => { setStep("details"); window.scrollTo({ top: 0 }); }} data-testid={MAKER.styleNext}>next: the details</button>
            {!named && <p className="field-hint" data-testid={MAKER.styleNameHint}>add {birthday ? "whose birthday it is" : wedding || usWedding ? "the bride's and groom's names" : "a party name"} to continue</p>}
          </div>
        ) : (
        <div className="editor-fields">
          {(wedding || usWedding) && <WeddingNames title={fields.title} onChange={set("title")} ids={{ a: "d-name-a", b: "d-name-b" }} testIds={{ a: "details-name-a", b: "details-name-b" }} />}
          <Field label="one line" htmlFor="f-line">
            <Counted id="f-line" value={fields.line} onChange={set("line")} max={90} placeholder={birthday ? "come hungry, leave with cake" : wedding || usWedding ? "together with their families" : "bring your loudest laugh"} testId={MAKER.line} />
            <ToneWriter fields={fields} onPick={set("line")} occasion={occasion} />
          </Field>
          {wedding && <FamiliesField fields={fields} set={set} />}
          {birthday && <BirthdayFields fields={fields} set={set} />}
          {wedding ? <WeddingEvents events={fields.events} update={(fn) => setFields((f) => ({ ...f, events: fn(f.events) }))} main={fields} setMain={setFields} /> : <>
            <Field label="when">
              <WhenPicker value={fields.when} onChange={set("when")} />
            </Field>
            <Field label="where" htmlFor="f-where" hint="only guests who say “I'm in” get to see the address">
              <WhereField fields={fields} setFields={setFields} />
            </Field>
            <Field label="dress code (optional)" htmlFor="f-dress">
              <TextInput id="f-dress" value={fields.dress_code} onChange={set("dress_code")} maxLength={80} placeholder="all black, one sparkle" testId={MAKER.dress} />
            </Field>
          </>}
          {!usWedding && !wedding && <BringList items={fields.bring} onChange={set("bring")} drafts={drafts} none={fields.bring_none} onNone={set("bring_none")} />}
          {usWedding && <>
            <Field label="registry link (optional)" htmlFor="f-registry">
              <TextInput id="f-registry" value={fields.registry_url} onChange={set("registry_url")} maxLength={300} placeholder="https://…" testId={MAKER.registry} />
            </Field>
            <Field label="hotel block link (optional)" htmlFor="f-hotel">
              <TextInput id="f-hotel" value={fields.hotel_url} onChange={set("hotel_url")} maxLength={300} placeholder="https://…" testId={MAKER.hotel} />
            </Field>
            <BringList kind="meals" items={fields.meals} onChange={set("meals")} drafts={drafts} />
          </>}
          {occasion === "outdoor_party" && <BringList kind="carry" items={fields.carry || []} onChange={set("carry")} drafts={drafts} />}
          <PlusLimit value={fields.plus_ones_max ?? null} onChange={set("plus_ones_max")} />
          <SongField value={song} onChange={setSong} onStatus={setSongOk} clip={clip} onClip={setClip} meta={songMeta} onMeta={setSongMeta} />
          {error && <FailNote text={error} onRetry={() => send()} testId={MAKER.formError} />}
          <button type="button" className="pill pill-ink pill-big" disabled={!ready || busy} onClick={create} data-testid={MAKER.create}>
            {busy && <Loader2 size={16} className="spin" />} {editId ? "save changes" : "make my invite"}
          </button>
          {hint && <p className="field-hint" data-testid={MAKER.createHint}>{hint}</p>}
          {!hint && isLoaded && !isSignedIn && <p className="field-hint" data-testid={MAKER.createSignHint}>sign in to send your invite and keep your guest list</p>}
        </div>
        )}
      </div>
    </main>
  );
}
