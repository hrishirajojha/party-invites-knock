import { useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { BudgetControl } from "@/components/studio/BudgetControl";
import { api, errorText } from "@/lib/api";
import { FailNote } from "@/components/FailNote";
import { failToast } from "@/lib/failToast";
import { BRAND_NAME } from "@/config/brand";
import { OCCASIONS } from "@/config/occasions";
import { STUDIO } from "@/constants/testIds";
import { PasscodeGate } from "@/components/studio/PasscodeGate";
import { StudioCard } from "@/components/studio/StudioCard";
import { OpeningCard } from "@/components/studio/OpeningCard";
import { CakeCard } from "@/components/studio/CakeCard";
import { PairCard } from "@/components/studio/PairCard";
import { PatternCard } from "@/components/studio/PatternCard";
import { Upload } from "lucide-react";

const TOKEN_KEY = "kk_studio_token";

const useStudioTemplates = (token, onExpired) =>
  useQuery({
    queryKey: ["studio-templates", token],
    enabled: !!token,
    queryFn: async () => {
      try {
        const { data } = await api.get("/studio/templates", { headers: { "X-Studio-Token": token } });
        return data;
      } catch (e) {
        if (e?.response?.status === 401) onExpired();
        throw e;
      }
    },
    refetchInterval: (q) => (q.state.data?.some((t) => t.status === "generating") ? 4000 : false),
  });

// a new door photo, used as it is; it starts with the default corners and bell to fine-tune
const DoorUpload = ({ token, refresh }) => {
  const [busy, setBusy] = useState(false);
  const pick = async (e) => {
    const file = e.target.files?.[0];
    e.target.value = "";
    if (!file) return;
    setBusy(true);
    try {
      const body = new FormData();
      body.append("file", file);
      await api.post("/studio/openings", body, { headers: { "X-Studio-Token": token } });
      toast.success("Door uploaded: drag its corners and the bell to fit");
      refresh();
    } catch (err) { failToast(err); } finally { setBusy(false); }
  };
  return (
    <label className={`pill s-upload ${busy ? "is-busy" : ""}`} data-testid={STUDIO.doorUpload}>
      <Upload size={15} /> {busy ? "uploading…" : "upload a door image"}
      <input type="file" accept="image/*" onChange={pick} disabled={busy} hidden data-testid={STUDIO.doorUploadInput} />
    </label>
  );
};

// looks grouped the way hosts meet them: occasions, and each seasonal kind
const SECTIONS = [
  ...OCCASIONS.filter((o) => o.id !== "seasonal_party").map((o) => ({ label: o.label, match: (t) => t.occasion === o.id && !t.theme })),
  { label: "Seasonal party · Christmas", match: (t) => t.occasion === "seasonal_party" && t.group === "christmas" },
  { label: "Seasonal party · New Year's Eve", match: (t) => t.occasion === "seasonal_party" && t.group === "new_year" },
];

// when each seasonal kind shows on "Pick a look" (month-day, every year)
const SeasonDates = ({ token }) => {
  const { data, refetch } = useQuery({ queryKey: ["studio-seasons"],
    queryFn: async () => (await api.get("/studio/seasons", { headers: { "X-Studio-Token": token } })).data });
  const [edit, setEdit] = useState({});
  const save = async (id) => {
    try {
      await api.patch(`/studio/seasons/${id}`, edit[id], { headers: { "X-Studio-Token": token } });
      toast.success("Dates saved"); setEdit((e) => ({ ...e, [id]: undefined })); refetch();
    } catch (e) { failToast(e); }
  };
  return (
    <section className="s-group" data-testid="studio-seasons">
      <h2 className="s-group-title">Seasonal kinds <span className="mono-label">shown only between these dates (month-day)</span></h2>
      {data?.map((s) => {
        const v = { starts: s.starts, ends: s.ends, ...edit[s.id] };
        const set = (k) => (e) => setEdit((x) => ({ ...x, [s.id]: { ...v, [k]: e.target.value } }));
        return (
          <div key={s.id} className="s-row season-row">
            <span className="s-name">{s.label}</span>
            <input className="ink-input season-date" value={v.starts} onChange={set("starts")} placeholder="12-01" aria-label={`${s.label} starts`} data-testid={`studio-season-starts-${s.id}`} />
            <span className="mono-label">to</span>
            <input className="ink-input season-date" value={v.ends} onChange={set("ends")} placeholder="01-01" aria-label={`${s.label} ends`} data-testid={`studio-season-ends-${s.id}`} />
            <span className="mono-label">{s.in_season ? "showing now" : "hidden now"}</span>
            <button type="button" className="pill" onClick={() => save(s.id)} disabled={!edit[s.id]} data-testid={`studio-season-save-${s.id}`}>save</button>
          </div>
        );
      })}
    </section>
  );
};

const Group = ({ occasion, items, token, refresh }) => (
  <section className="s-group">
    <h2 className="s-group-title">{occasion.label} <span className="mono-label">{items.length} {{ opening: "opening", background: "background", pattern: "pattern" }[items[0].kind] || "template"}{items.length === 1 ? "" : "s"} · {items.filter((t) => t.approved).length} approved</span></h2>
    {items[0].kind === "opening" && <DoorUpload token={token} refresh={refresh} />}
    <div className="s-grid">
      {items.map((t) => (t.kind === "pattern" ? <PatternCard key={t.id} t={t} token={token} onChanged={refresh} />
        : t.corners ? <OpeningCard key={t.id} t={t} token={token} onChanged={refresh} />
        : t.cake ? <CakeCard key={t.id} t={t} token={token} onChanged={refresh} />
        : t.effect ? <PairCard key={t.id} t={t} token={token} onChanged={refresh} />
        : <StudioCard key={t.id} t={t} token={token} onChanged={refresh} />))}
    </div>
  </section>
);

export default function StudioPage() {
  const [token, setToken] = useState(() => localStorage.getItem(TOKEN_KEY));
  const qc = useQueryClient();
  const expire = () => { localStorage.removeItem(TOKEN_KEY); setToken(null); };
  const { data, isLoading, isError, error, refetch } = useStudioTemplates(token, expire);
  const refresh = () => qc.invalidateQueries({ queryKey: ["studio-templates"] });

  if (!token) return <PasscodeGate onToken={(t) => { localStorage.setItem(TOKEN_KEY, t); setToken(t); }} />;

  const missing = data?.filter((t) => !t.image_url && t.status !== "generating").length || 0;
  const generateMissing = async () => {
    try {
      await api.post("/studio/generate-missing", { model: "detailed" }, { headers: { "X-Studio-Token": token } });
      refresh();
    } catch (e) { failToast(e); }
  };

  return (
    <main className="studio fade-in" data-testid={STUDIO.page}>
      <header className="studio-head">
        <p className="wordmark">{BRAND_NAME}</p>
        <h1 className="headline">the <em>studio</em></h1>
        <p className="studio-sub">Approve the artwork here. Only approved templates show up for hosts.</p>
        <BudgetControl token={token} />
        {missing > 0 && (
          <button className="pill" onClick={generateMissing} data-testid={STUDIO.generateMissing}>
            generate {missing} missing
          </button>
        )}
      </header>
      {isLoading && <p className="mono-label">loading templates…</p>}
      {isError && <FailNote text={errorText(error)} onRetry={() => refetch()} testId="studio-load-failed" />}
      {data && <SeasonDates token={token} />}
      {data && SECTIONS.map((sec) => {
        const items = data.filter((t) => t.kind === "template" && sec.match(t));
        return items.length ? <Group key={sec.label} occasion={sec} items={items} token={token} refresh={refresh} /> : null;
      })}
      {data?.some((t) => t.kind === "opening") && (
        <Group occasion={{ label: "Openings" }} items={[...data.filter((t) => t.kind === "opening")].sort((a, b) => (b.effect ? 1 : 0) - (a.effect ? 1 : 0) || a.order - b.order)} token={token} refresh={refresh} />
      )}
      {data?.some((t) => t.kind === "pattern") && (
        <Group occasion={{ label: "Home card patterns" }} items={data.filter((t) => t.kind === "pattern")} token={token} refresh={refresh} />
      )}
      {data?.some((t) => t.kind === "background") && (
        <Group occasion={{ label: "Backgrounds" }} items={data.filter((t) => t.kind === "background")} token={token} refresh={refresh} />
      )}
    </main>
  );
}
