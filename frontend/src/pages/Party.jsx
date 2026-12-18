import { useState } from "react";
import { placeLine } from "@/lib/place";
import { Link, useParams } from "react-router-dom";
import { toast } from "sonner";
import { failToast } from "@/lib/failToast";
import { useHostApi } from "@/lib/host";
import { PlusLimit } from "@/components/maker/PlusLimit";
import { FileDown, Pencil, Share2 } from "lucide-react";
import { HOST, HOSTAUTH } from "@/constants/testIds";
import { useCsv, useParty } from "@/lib/useParty";
import { HostShell, Refused } from "@/components/host/HostShell";
import { Claims, Counts, GuestList } from "@/components/host/GuestList";

export default function PartyPage() {
  const { id } = useParams();
  const { data, isLoading, isError, error, refetch } = useParty(id);
  const csv = useCsv();
  const hostApi = useHostApi();
  const [saving, setSaving] = useState(false);
  const setLimit = async (max) => {
    setSaving(true);
    try { await hostApi("put", `/manage/${id}/plus-ones`, { data: { max } }); await refetch(); toast.success("plus-ones limit saved"); }
    catch (e) { failToast(e, () => setLimit(max)); }
    finally { setSaving(false); }
  };
  if (isError) return <Refused error={error} />;
  if (isLoading) return <HostShell><p className="mono-label">loading…</p></HostShell>;
  return (
    <HostShell testId={HOSTAUTH.partyPage}>
      <Link to="/parties" className="back-link" data-testid={HOSTAUTH.backToParties}>← my invites</Link>
      <h1 className="headline">{data.invite.fields.title} <em>guest list</em></h1>
      <p className="keep-case h-when"><span className="g-date">{data.when_label}</span> <span className="mono-label keep-case">{placeLine(data.invite.fields.where, data.invite.fields.area)}</span></p>
      <Counts counts={data.counts} occasion={data.invite.occasion} />
      <GuestList guests={data.guests} limit={data.invite.fields.plus_ones_max ?? 5} occasion={data.invite.occasion} />
      <PlusLimit value={data.invite.fields.plus_ones_max ?? null} onChange={setLimit} disabled={saving} />
      <Claims bring={data.bring} />
      <div className="s-row">
        <button type="button" className="pill pill-ink" onClick={() => csv(id)} data-testid={HOST.csv}><FileDown size={15} /> download guest list</button>
        <Link to={`/make/${data.invite.occasion}/${data.invite.template_id}?edit=${id}`} className="pill" data-testid="party-edit"><Pencil size={15} /> edit the invite</Link>
        <Link to={`/parties/${id}/out`} className="pill" data-testid={HOSTAUTH.shareAgain}><Share2 size={15} /> share the invite</Link>
      </div>
    </HostShell>
  );
}
