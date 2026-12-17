import { useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { BudgetControl } from "@/components/studio/BudgetControl";
import { api, errorText } from "@/lib/api";
import { BRAND_NAME } from "@/config/brand";
import { OCCASIONS } from "@/config/occasions";
import { STUDIO } from "@/constants/testIds";
import { PasscodeGate } from "@/components/studio/PasscodeGate";
import { StudioCard } from "@/components/studio/StudioCard";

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

const Group = ({ occasion, items, token, refresh }) => (
  <section className="s-group">
    <h2 className="s-group-title">{occasion.label} <span className="mono-label">{items.length} {items[0].kind === "opening" ? "openings" : "templates"} · {items.filter((t) => t.approved).length} approved</span></h2>
    <div className="s-grid">
      {items.map((t) => <StudioCard key={t.id} t={t} token={token} onChanged={refresh} />)}
    </div>
  </section>
);

export default function StudioPage() {
  const [token, setToken] = useState(() => localStorage.getItem(TOKEN_KEY));
  const qc = useQueryClient();
  const expire = () => { localStorage.removeItem(TOKEN_KEY); setToken(null); };
  const { data, isLoading, isError, error } = useStudioTemplates(token, expire);
  const refresh = () => qc.invalidateQueries({ queryKey: ["studio-templates"] });

  if (!token) return <PasscodeGate onToken={(t) => { localStorage.setItem(TOKEN_KEY, t); setToken(t); }} />;

  const missing = data?.filter((t) => !t.image_url && t.status !== "generating").length || 0;
  const generateMissing = async () => {
    try {
      await api.post("/studio/generate-missing", { model: "detailed" }, { headers: { "X-Studio-Token": token } });
      refresh();
    } catch (e) { toast.error(errorText(e)); }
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
      {isError && <p className="form-error">{errorText(error)}</p>}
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
