import { Link, useParams } from "react-router-dom";
import { FileDown, Share2 } from "lucide-react";
import { HOST, HOSTAUTH } from "@/constants/testIds";
import { useCsv, useParty } from "@/lib/useParty";
import { HostShell, Refused } from "@/components/host/HostShell";
import { Claims, Counts, GuestList } from "@/components/host/GuestList";

export default function PartyPage() {
  const { id } = useParams();
  const { data, isLoading, isError, error } = useParty(id);
  const csv = useCsv();
  if (isError) return <Refused error={error} />;
  if (isLoading) return <HostShell><p className="mono-label">loading…</p></HostShell>;
  return (
    <HostShell testId={HOSTAUTH.partyPage}>
      <Link to="/parties" className="back-link" data-testid={HOSTAUTH.backToParties}>← my parties</Link>
      <h1 className="headline">{data.invite.fields.title} <em>guest list</em></h1>
      <p className="mono-label keep-case h-when">{data.when_label} · {data.invite.fields.where}</p>
      <Counts counts={data.counts} />
      <GuestList guests={data.guests} />
      <Claims bring={data.bring} />
      <div className="s-row">
        <button type="button" className="pill pill-ink" onClick={() => csv(id)} data-testid={HOST.csv}><FileDown size={15} /> download guest list</button>
        <Link to={`/parties/${id}/out`} className="pill" data-testid={HOSTAUTH.shareAgain}><Share2 size={15} /> share the invite</Link>
      </div>
    </HostShell>
  );
}
