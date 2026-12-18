import { useState } from "react";
import { Loader2, PenLine } from "lucide-react";
import { toast } from "sonner";
import { api } from "@/lib/api";
import { failToast } from "@/lib/failToast";
import { MAKER } from "@/constants/testIds";

const TONES = ["sweet", "funny", "dramatic"];

export const ToneWriter = ({ fields, onPick, occasion }) => {
  const wedding = ["indian_wedding", "us_wedding"].includes(occasion);
  const [options, setOptions] = useState(null);
  const [busy, setBusy] = useState(false);
  const write = async () => {
    if (!fields.title.trim()) { toast.error(wedding ? "Add the bride's and groom's names first" : "Add a party name first"); return; }
    setBusy(true);
    try {
      const { data } = await api.post("/write-line", { title: fields.title, when: fields.when, dress_code: fields.dress_code, occasion });
      setOptions(data);
    } catch (e) { failToast(e, write); } finally { setBusy(false); }
  };
  return (
    <div className="tone">
      <button type="button" className="pill" onClick={write} disabled={busy} data-testid={MAKER.writeForMe}>
        {busy ? <Loader2 size={15} className="spin" /> : <PenLine size={15} />} write it for me
      </button>
      {options && (
        <div className="tone-list fade-in">
          {TONES.map((t) => (
            <button key={t} type="button" className="tone-opt" onClick={() => onPick(options[t])} data-testid={MAKER.tone(t)}>
              <span className="mono-label">{t}</span>
              <span className="tone-text">{options[t]}</span>
            </button>
          ))}
        </div>
      )}
    </div>
  );
};
