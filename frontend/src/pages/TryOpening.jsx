import { useState } from "react";
import { useParams, useSearchParams } from "react-router-dom";
import { SAMPLE } from "@/config/occasions";
import { useOpening, useTemplates } from "@/lib/queries";
import { ArtFrame } from "@/components/invite/ArtFrame";
import { InviteText } from "@/components/invite/InviteText";
import { DoorOpening } from "@/components/guest/DoorOpening";
import { CakeOpening } from "@/components/guest/CakeOpening";
import { PairOpening } from "@/components/guest/PairOpening";

const TITLES = { indian_wedding: "Asha & Ravi", us_wedding: "Asha & Ravi" };

// an approved opening, full screen as a guest meets it, with a sample invite behind it (for checking openings)
export default function TryOpeningPage() {
  const { occasion } = useParams();
  const [params] = useSearchParams();
  const { data: o, isLoading } = useOpening(occasion, params.get("group") || undefined);
  const { data: looks } = useTemplates(occasion, { group: params.get("group") || undefined });
  const [round, setRound] = useState(0);
  if (isLoading) return <p className="mono-label g-pad">opening…</p>;
  if (!o) return <p className="mono-label g-pad" data-testid="try-none">no approved opening for this occasion</p>;
  const look = looks?.[0];
  const title = TITLES[occasion] || SAMPLE[occasion]?.title || "Your party";
  const card = look ? <ArtFrame template={look}><InviteText template={look} content={{ ...SAMPLE[occasion], title }} /></ArtFrame>
    : <div className="try-card">{title}</div>;
  const Opening = o.cake ? CakeOpening : o.corners ? DoorOpening : PairOpening;
  return (
    <div className="guest-bg guest-door" data-testid="try-opening">
      <div className="phone">
        <Opening key={round} opening={o} title={title} onOpened={() => setTimeout(() => setRound((n) => n + 1), 2500)}>{card}</Opening>
      </div>
    </div>
  );
}
