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

const Group = ({ occasion, items, token, refresh }) => (
  <section className="s-group">
    <h2 className="s-group-title">{occasion.label} <span className="mono-label">{items.length} {{ opening: "opening", background: "background" }[items[0].kind] || "template"}{items.length === 1 ? "" : "s"} · {items.filter((t) => t.approved).length} approved</span></h2>
    {items[0].kind === "opening" && <DoorUpload token={token} refresh={refresh} />}
    <div className="s-grid">
      {items.map((t) => (t.corners
        ? <OpeningCard key={t.id} t={t} token={token} onChanged={refresh} />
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
      {data && OCCASIONS.map((o) => {
        const items = data.filter((t) => t.occasion === o.id && t.kind === "template");
        return items.length ? <Group key={o.id} occasion={o} items={items} token={token} refresh={refresh} /> : null;
      })}
      {data?.some((t) => t.kind === "opening") && (
        <Group occasion={{ label: "Openings" }} items={data.filter((t) => t.kind === "opening")} token={token} refresh={refresh} />
      )}
      {data?.some((t) => t.kind === "background") && (
        <Group occasion={{ label: "Backgrounds" }} items={data.filter((t) => t.kind === "background")} token={token} refresh={refresh} />
      )}
    </main>
  );
}
