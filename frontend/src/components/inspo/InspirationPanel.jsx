import { useEffect, useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Link, useLocation } from "react-router-dom";
import { useAuth } from "@clerk/react";
import { Loader2 } from "lucide-react";
import { FAILED, api, errorText } from "@/lib/api";
import { FailNote } from "@/components/FailNote";
import { inspoStore } from "@/lib/inspoStore";
import { earlyFields } from "@/lib/earlyFields";
import { INSPO } from "@/constants/testIds";
import { SourcePicker } from "@/components/inspo/SourcePicker";
import { InspoResults } from "@/components/inspo/InspoResults";
import { RefStrip } from "@/components/inspo/RefStrip";

// The studio owner's passcode session lifts the inspiration caps for testing.
const owner = () => { const t = localStorage.getItem("kk_studio_token"); return t ? { "X-Studio-Token": t } : {}; };

const useInspoSession = (saved) =>
  useQuery({
    queryKey: ["inspo", saved?.id],
    enabled: !!saved,
    queryFn: async () => (await api.get(`/inspo/${saved.id}`, { headers: { "X-Inspo-Token": saved.token, ...owner() } })).data,
    refetchInterval: (q) => (q.state.data?.generating ? 1500 : false),  // each option shows the moment it is ready
  });

// Limit messages read in the normal ink colour, with a way straight to the presets.
const CapNote = ({ text, onPresets }) => (
  <div className="cap-note" role="status" data-testid={INSPO.cap}>
    <p>{text}</p>
    <button type="button" className="pill" onClick={onPresets} data-testid={INSPO.seePresets}>see presets</button>
  </div>
);

const SignInNote = () => {
  const { pathname } = useLocation();
  return (
    <div className="cap-note" role="status" data-testid={INSPO.signinGate}>
      <p>sign in to make your own look</p>
      <Link to={`/sign-in?next=${encodeURIComponent(pathname)}`} className="pill pill-ink" data-testid={INSPO.signinButton}>sign in</Link>
    </div>
  );
};

const useOwner = () => useQuery({
  queryKey: ["inspo-owner"],
  queryFn: async () => (localStorage.getItem("kk_studio_token") ? (await api.get("/inspo/owner", { headers: owner() })).data.owner : false),
  staleTime: 60000,
});

// never the bare "That didn't work": say what happened and that the pictures are still here
const SOFT = "Something went wrong on our side. Your pictures are saved, try again in a minute.";
const calm = (e) => (errorText(e) === FAILED ? SOFT : errorText(e));

export const InspirationPanel = ({ onPresets, occasion = "house_party" }) => {
  const qc = useQueryClient();
  const { isSignedIn, getToken } = useAuth();
  const { data: isOwner } = useOwner();
  const signedHeaders = async () => (isSignedIn ? { Authorization: `Bearer ${await getToken()}` } : {});
  const [refs, setRefsState] = useState(inspoStore.getRefs());
  const [saved, setSaved] = useState(inspoStore.getSession());
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [cap, setCap] = useState(null);  // { code, text } when a limit or sign-in stops new artwork
  const { data: s, isError } = useInspoSession(saved);
  useEffect(() => { if (isError && saved) { inspoStore.clear(); setSaved(null); } }, [isError, saved]);
  const setRefs = (r) => { inspoStore.setRefs(r); setRefsState(r); };

  const analyze = async () => {
    setError(""); setCap(null);
    if (!isOwner && !isSignedIn) { setCap({ code: "signin" }); return; }  // the images stay where they are
    setBusy(true);
    const form = new FormData();
    form.append("pins", refs.filter((r) => r.kind === "pin").map((r) => r.pinId).join(","));
    refs.filter((r) => r.kind === "upload").forEach((r) => form.append("files", r.file));
    form.append("occasion", occasion);
    try {
      const { data } = await api.post("/inspo/analyze", form, { headers: { ...owner(), ...(await signedHeaders()) } });
      const next = { id: data.session_id, token: data.token, refCount: data.ref_count };
      inspoStore.setSession(next);
      qc.setQueryData(["inspo", next.id], data);
      setSaved(next);
    } catch (e) {
      if (e.response?.data?.code) setCap({ code: e.response.data.code, text: errorText(e), retry: analyze });
      else setError(calm(e));
    } finally { setBusy(false); }
  };

  const generate = async (keep, decorations, bringBack = []) => {
    if (!isOwner && !isSignedIn) { setCap({ code: "signin" }); return; }
    setBusy(true); setCap(null);
    try {
      const { data } = await api.post(`/inspo/${saved.id}/generate`, { keep, decorations, bring_back: bringBack },
        { headers: { "X-Inspo-Token": saved.token, ...owner(), ...(await signedHeaders()) } });
      qc.setQueryData(["inspo", saved.id], data);
    } catch (e) {
      setCap({ code: e.response?.data?.code || "error", text: calm(e), retry: () => generate(keep, decorations, bringBack) });
      qc.invalidateQueries({ queryKey: ["inspo", saved.id] });
    } finally { setBusy(false); }
  };

  const retry = async () => {
    setBusy(true); setCap(null);
    try {
      const { data } = await api.post(`/inspo/${saved.id}/retry`, {}, { headers: { "X-Inspo-Token": saved.token, ...owner() } });
      qc.setQueryData(["inspo", saved.id], data);
    } catch (e) { setCap({ code: "error", text: errorText(e), retry }); qc.invalidateQueries({ queryKey: ["inspo", saved.id] }); }
    finally { setBusy(false); }
  };

  const restart = () => { inspoStore.clear(); earlyFields.clear(); setSaved(null); setRefsState([]); setCap(null); };
  const note = !cap ? null : cap.code === "signin" ? <SignInNote />
    : cap.code === "error" ? <FailNote text={cap.text} onRetry={cap.retry} testId={INSPO.cap} />
      : <CapNote text={cap.text} onPresets={onPresets} />;

  return (
    <div className="inspo" data-testid={INSPO.panel}>
      {isOwner && <p className="owner-badge" data-testid={INSPO.ownerBadge}>owner mode: no limits</p>}
      {!s && (
        <>
          <SourcePicker refs={refs} onChange={setRefs} />
          <button type="button" className="pill pill-ink pill-big" disabled={!refs.length || busy} onClick={analyze} data-testid={INSPO.analyze}>
            {busy && <Loader2 size={16} className="spin" />} {busy ? "reading your images…" : "use my inspiration"}
          </button>
          {error && <FailNote text={error} onRetry={analyze} testId={INSPO.analyzeError} />}
          {note}
        </>
      )}
      {s && (
        <>
          <RefStrip />
          <InspoResults s={s} onGenerate={generate} onRetry={retry} busy={busy} capMessage={note} />
          <button type="button" className="back-link" onClick={restart} data-testid={INSPO.restart}>start over with other images</button>
        </>
      )}
    </div>
  );
};
