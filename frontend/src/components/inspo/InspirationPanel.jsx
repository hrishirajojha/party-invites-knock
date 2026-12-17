import { useEffect, useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Loader2 } from "lucide-react";
import { api, errorText } from "@/lib/api";
import { inspoStore } from "@/lib/inspoStore";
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
    refetchInterval: (q) => (q.state.data?.generating ? 4000 : false),
  });

export const InspirationPanel = () => {
  const qc = useQueryClient();
  const [refs, setRefsState] = useState(inspoStore.getRefs());
  const [saved, setSaved] = useState(inspoStore.getSession());
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [cap, setCap] = useState("");
  const { data: s, isError } = useInspoSession(saved);
  useEffect(() => { if (isError && saved) { inspoStore.clear(); setSaved(null); } }, [isError, saved]);
  const setRefs = (r) => { inspoStore.setRefs(r); setRefsState(r); };

  const analyze = async () => {
    setBusy(true); setError(""); setCap("");
    const form = new FormData();
    form.append("pins", refs.filter((r) => r.kind === "pin").map((r) => r.pinId).join(","));
    refs.filter((r) => r.kind === "upload").forEach((r) => form.append("files", r.file));
    try {
      const { data } = await api.post("/inspo/analyze", form, { headers: owner() });
      const next = { id: data.session_id, token: data.token, refCount: data.ref_count };
      inspoStore.setSession(next);
      qc.setQueryData(["inspo", next.id], data);
      setSaved(next);
    } catch (e) { setError(errorText(e)); } finally { setBusy(false); }
  };

  const generate = async (keep, decorations, bringBack = []) => {
    setBusy(true); setCap("");
    try {
      const { data } = await api.post(`/inspo/${saved.id}/generate`, { keep, decorations, bring_back: bringBack }, { headers: { "X-Inspo-Token": saved.token, ...owner() } });
      qc.setQueryData(["inspo", saved.id], data);
    } catch (e) {
      setCap(errorText(e));
      qc.invalidateQueries({ queryKey: ["inspo", saved.id] });
    } finally { setBusy(false); }
  };

  const retry = async () => {
    setBusy(true); setCap("");
    try {
      const { data } = await api.post(`/inspo/${saved.id}/retry`, {}, { headers: { "X-Inspo-Token": saved.token, ...owner() } });
      qc.setQueryData(["inspo", saved.id], data);
    } catch (e) { setCap(errorText(e)); qc.invalidateQueries({ queryKey: ["inspo", saved.id] }); }
    finally { setBusy(false); }
  };

  const restart = () => { inspoStore.clear(); setSaved(null); setRefsState([]); setCap(""); };

  return (
    <div className="inspo" data-testid={INSPO.panel}>
      {!s && (
        <>
          <SourcePicker refs={refs} onChange={setRefs} />
          <button type="button" className="pill pill-ink pill-big" disabled={!refs.length || busy} onClick={analyze} data-testid={INSPO.analyze}>
            {busy && <Loader2 size={16} className="spin" />} {busy ? "reading your inspiration…" : "use my inspiration"}
          </button>
          {error && <p className="form-error" role="alert" data-testid={INSPO.analyzeError}>{error}</p>}
        </>
      )}
      {s && (
        <>
          <RefStrip />
          <InspoResults s={s} onGenerate={generate} onRetry={retry} busy={busy} capMessage={cap} />
          <button type="button" className="back-link" onClick={restart} data-testid={INSPO.restart}>start over with other images</button>
        </>
      )}
    </div>
  );
};
