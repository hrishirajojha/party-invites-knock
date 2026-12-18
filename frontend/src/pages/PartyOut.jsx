import { Link, useParams } from "react-router-dom";
import { placeLine } from "@/lib/place";
import { Users } from "lucide-react";
import { HOST, HOSTAUTH } from "@/constants/testIds";
import { useParty } from "@/lib/useParty";
import { HostShell, Refused } from "@/components/host/HostShell";
import { SharePanel } from "@/components/host/SharePanel";

export default function PartyOutPage() {
  const { id } = useParams();
  const { data, isLoading, isError, error } = useParty(id);
  if (isError) return <Refused error={error} />;
  if (isLoading) return <HostShell><p className="mono-label">loading…</p></HostShell>;
  return (
    <HostShell testId={HOST.page}>
      <h1 className="headline">{data.invite.fields.title} <em>is out</em></h1>
      <p className="keep-case h-when"><span className="g-date">{data.when_label}</span> <span className="mono-label keep-case">{placeLine(data.invite.fields.where, data.invite.fields.area)}</span></p>
      <SharePanel invite={data.invite} />
      <Link to={`/parties/${id}`} className="pill pill-ink pill-big" data-testid={HOSTAUTH.seeGuests}><Users size={16} /> see your guest list</Link>
    </HostShell>
  );
}
