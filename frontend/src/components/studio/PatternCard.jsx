import { useEffect, useState } from "react";
import { toast } from "sonner";
import { api, artUrl } from "@/lib/api";
import { failToast } from "@/lib/failToast";
import { OCCASIONS } from "@/config/occasions";
import { STUDIO } from "@/constants/testIds";

// a home card's printed tile: shown repeated, as it sits on the card, with its approval switch
export const PatternCard = ({ t, token, onChanged }) => {
  const [approved, setApproved] = useState(t.approved);
  useEffect(() => { setApproved(t.approved); }, [t.approved]);
  const toggle = async () => {
    const next = !approved;
    setApproved(next);
    try {
      await api.patch(`/studio/templates/${t.id}`, { approved: next }, { headers: { "X-Studio-Token": token } });
      toast.success(`${t.name} ${next ? "approved" : "unapproved"}`);
      onChanged();
    } catch (e) { failToast(e); setApproved(t.approved); }
  };
  const card = OCCASIONS.find((o) => o.id === t.occasion)?.label || t.occasion;
  return (
    <article className="s-card" data-testid={`studio-pattern-${t.occasion}`}>
      <div className="s-card-head"><span className="s-name">{t.name}</span><span className="mono-label">{card} card</span></div>
      <div className="s-pattern" style={{ backgroundImage: `url(${artUrl(t.image_url)})` }} role="img" aria-label={`${t.name}, repeated`} />
      <div className="s-row">
        <button type="button" role="switch" aria-checked={approved} className={`toggle ${approved ? "is-on" : ""}`}
          onClick={toggle} disabled={!t.image_url} data-testid={STUDIO.approved(t.id)}>
          <span className="toggle-dot" /> approved
        </button>
      </div>
    </article>
  );
};
