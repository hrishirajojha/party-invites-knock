import { Link } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { Pencil, Plus } from "lucide-react";
import { BACKEND_URL } from "@/lib/api";
import { formatWhen } from "@/lib/format";
import { useHostApi } from "@/lib/host";
import { HOSTAUTH } from "@/constants/testIds";
import { HostShell } from "@/components/host/HostShell";
import { Img } from "@/components/common/Img";

const PartyRow = ({ p, i }) => (
  <li>
    <Link to={`/parties/${p.id}`} className="party-row" data-testid={HOSTAUTH.partyRow(i)}>
      <span className="party-thumb ph"><Img src={`${BACKEND_URL}${p.thumb}`} alt="" loading="lazy" /></span>
      <span className="party-text">
        <span className="party-name" data-testid={HOSTAUTH.partyName(i)}>{p.title}</span>
        <span className="mono-label keep-case">{formatWhen(p.when)}</span>
        <span className="party-counts" data-testid={HOSTAUTH.partyCounts(i)}>
          {p.occasion === "us_wedding" ? <><span><b>{p.counts.in}</b> attending</span><span><b>{p.counts.out}</b> not attending</span></>
            : <><span><b>{p.counts.in}</b> I'm in</span><span><b>{p.counts.maybe}</b> maybe</span><span><b>{p.counts.out}</b> can't</span></>}
        </span>
      </span>
    </Link>
    <Link to={`/make/${p.occasion}/${p.template_id}?edit=${p.id}`} className="pill party-edit" data-testid={`party-edit-${i}`}><Pencil size={14} /> edit</Link>
  </li>
);

export default function PartiesPage() {
  const hostApi = useHostApi();
  const { data, isLoading } = useQuery({ queryKey: ["parties"], queryFn: async () => (await hostApi("get", "/my/parties")).data });
  return (
    <HostShell testId={HOSTAUTH.partiesPage}>
      <Link to="/make/house_party" className="pill pill-ink pill-big parties-new" data-testid={HOSTAUTH.makeAnother}><Plus size={16} /> make another invite</Link>
      <h1 className="headline">My <em>invites</em></h1>
      {isLoading ? <p className="mono-label">loading…</p> : data?.length ? (
        <ul className="party-list">{data.map((p, i) => <PartyRow key={p.id} p={p} i={i} />)}</ul>
      ) : <p className="field-hint" data-testid={HOSTAUTH.empty}>no parties yet. your invites show up here once you make one.</p>}
    </HostShell>
  );
}
