import { useEffect, useState } from "react";
import { Navigate, useNavigate, useParams } from "react-router-dom";
import { Loader2 } from "lucide-react";
import { api, errorText } from "@/lib/api";
import { formatWhen } from "@/lib/format";
import { useLook, useLookStyle, useServerLayout, useSpot, useTemplates } from "@/lib/queries";
import { useTextMove } from "@/lib/useTextMove";
import { inspoStore } from "@/lib/inspoStore";
import { RefStrip } from "@/components/inspo/RefStrip";
import { HIDDEN_WHERE } from "@/config/occasions";
import { MAKER } from "@/constants/testIds";
import { MakerTop } from "@/components/maker/MakerTop";
import { Field } from "@/components/maker/Field";
import { BringList } from "@/components/maker/BringList";
import { ToneWriter } from "@/components/maker/ToneWriter";
import { SongField } from "@/components/maker/SongField";
import { StyleControls } from "@/components/maker/StyleControls";
import { applyStyle, defaultPick, reconcile, stylePayload } from "@/lib/style";
import { ArtFrame } from "@/components/invite/ArtFrame";
import { InviteText } from "@/components/invite/InviteText";
import { Dialog, DialogContent, DialogTitle, DialogTrigger } from "@/components/ui/dialog";

const EMPTY = { title: "", line: "", when: "", where: "", dress_code: "", bring: [] };

const TextInput = ({ id, value, onChange, testId, ...rest }) => (
  <input id={id} className="ink-input" value={value} onChange={(e) => onChange(e.target.value)} data-testid={testId} {...rest} />
);

const Counted = ({ value, max, testId, ...rest }) => (
  <div className="counted">
    <TextInput value={value} maxLength={max} testId={testId} {...rest} />
    <span className={`char-count mono-label ${value.length >= max ? "is-full" : ""}`} aria-live="polite" data-testid={`${testId}-count`}>{value.length}/{max}</span>
  </div>
);

const previewContent = (fields) => ({
  title: fields.title || "Your party name", line: fields.line,
  when: formatWhen(fields.when) || "the day · the time", where: fields.where ? HIDDEN_WHERE : "",
});

const PreviewArt = ({ template, variant, fields, layout }) => (
  <ArtFrame template={template}>
    <InviteText template={template} variantIndex={variant} content={previewContent(fields)} layout={layout} />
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

export default function EditorPage() {
  const { occasion, templateId } = useParams();
  const navigate = useNavigate();
  const custom = templateId.startsWith("cx-");
  const { data, isLoading: listLoading } = useTemplates(occasion);
  const { data: look, isLoading: lookLoading, isError: lookMissing } = useLook(custom ? templateId : null);
  const isLoading = custom ? lookLoading : listLoading;
  const [fields, setFields] = useState(EMPTY);
  const [step, setStep] = useState("style");
  const [pick, setPick] = useState(null);
  const { data: meta } = useLookStyle(templateId);
  const [spot, requestSpot] = useSpot(templateId);
  useEffect(() => {
    if (meta && !pick) { const p = defaultPick(meta); setPick(p); requestSpot(p.x, p.y, true); }
  }, [meta, pick, requestSpot]);
  useEffect(() => { if (spot) setPick((p) => (p ? reconcile(p, spot) : p)); }, [spot]);
  const { root, move } = useTextMove(meta, pick, setPick, requestSpot);
  const ready_ = pick && spot && pick.colour;
  const [song, setSong] = useState("");
  const [songOk, setSongOk] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const set = (k) => (v) => setFields((f) => ({ ...f, [k]: v }));
  const serverLayout = useServerLayout(ready_ ? { template_id: templateId, style: stylePayload(pick), ...previewContent(fields) } : null);

  if (isLoading) return <main className="maker"><MakerTop /><p className="mono-label">loading…</p></main>;
  const base = custom ? (lookMissing ? null : look) : data?.find((t) => t.id === templateId);
  if (!base) return <Navigate to={`/make/${occasion}`} replace />;
  const template = applyStyle(base, meta, pick, spot);
  const layout = serverLayout;

  const basicsDone = fields.title.trim() && fields.when && fields.where.trim();
  const ready = basicsDone && songOk !== false;
  const hint = !basicsDone ? "party name, when and where are needed"
    : songOk === false ? "the song link doesn't work. fix it or clear the field to continue" : null;
  const create = async () => {
    setBusy(true); setError("");
    try {
      const inspoToken = custom ? inspoStore.getSession()?.token : null;
      const { data: inv } = await api.post("/invites", { template_id: template.id, style: stylePayload(pick), fields, song_url: song.trim() || null, inspo_token: inspoToken });
      if (custom) inspoStore.clear();
      localStorage.setItem(`kk_manage_${inv.id}`, inv.manage_token);
      navigate(`/manage/${inv.id}?key=${encodeURIComponent(inv.manage_token)}`, { state: { fresh: true } });
    } catch (e) { setError(errorText(e)); setBusy(false); }
  };

  return (
    <main className="maker maker-wide fade-in">
      <MakerTop back={`/make/${occasion}`} />
      <h1 className="headline">{step === "style" ? <>Style your <em>text</em></> : <>Make it <em>yours</em></>}</h1>
      <div className="editor" ref={root}>
        <div className="editor-left">
          <Preview template={template} variant={0} fields={fields} layout={layout} />
          <div className="editor-side">
            {step === "details" && (
              <button type="button" className="pill" onClick={() => setStep("style")} data-testid={MAKER.editStyle}>change text style</button>
            )}
            <p className="field-hint preview-hint">tap the preview to see it full size</p>
          </div>
        </div>
        {step === "style" ? (
          <div className="editor-fields style-step" data-testid={MAKER.styleStep}>
            {custom && <RefStrip label="your inspiration, only you see this" />}
            <Field label="party name" htmlFor="f-title">
              <Counted id="f-title" value={fields.title} onChange={set("title")} max={40} placeholder="Rooftop Riot" testId={MAKER.title} />
            </Field>
            {meta && ready_ && move ? <StyleControls meta={meta} pick={pick} setPick={setPick} spot={spot} name={fields.title} move={move} />
              : <p className="mono-label">reading the artwork…</p>}
            <button type="button" className="pill pill-ink pill-big" disabled={!fields.title.trim() || !ready_}
              onClick={() => { setStep("details"); window.scrollTo({ top: 0 }); }} data-testid={MAKER.styleNext}>next: the details</button>
          </div>
        ) : (
        <div className="editor-fields">
          <Field label="one line" htmlFor="f-line">
            <Counted id="f-line" value={fields.line} onChange={set("line")} max={90} placeholder="bring your loudest laugh" testId={MAKER.line} />
            <ToneWriter fields={fields} onPick={set("line")} />
          </Field>
          <Field label="when" htmlFor="f-when">
            <TextInput id="f-when" type="datetime-local" value={fields.when} onChange={set("when")} testId={MAKER.when} />
          </Field>
          <Field label="where" htmlFor="f-where" hint="only guests who say “I'm in” get to see the address">
            <TextInput id="f-where" value={fields.where} onChange={set("where")} maxLength={200} placeholder="flat 4, 12 lime street" testId={MAKER.where} />
          </Field>
          <Field label="dress code (optional)" htmlFor="f-dress">
            <TextInput id="f-dress" value={fields.dress_code} onChange={set("dress_code")} maxLength={80} placeholder="all black, one sparkle" testId={MAKER.dress} />
          </Field>
          <BringList items={fields.bring} onChange={set("bring")} />
          <SongField value={song} onChange={setSong} onStatus={setSongOk} />
          {error && <p className="form-error" role="alert" data-testid={MAKER.formError}>{error}</p>}
          <button type="button" className="pill pill-ink pill-big" disabled={!ready || busy} onClick={create} data-testid={MAKER.create}>
            {busy && <Loader2 size={16} className="spin" />} make my invite
          </button>
          {hint && <p className="field-hint" data-testid={MAKER.createHint}>{hint}</p>}
        </div>
        )}
      </div>
    </main>
  );
}
