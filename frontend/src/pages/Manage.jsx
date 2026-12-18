import { useEffect, useState } from "react";
import { placeLine } from "@/lib/place";
import { Link, Navigate, useParams, useSearchParams } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { useAuth } from "@clerk/react";
import { FileDown } from "lucide-react";
import { api, errorText } from "@/lib/api";
import { FailNote } from "@/components/FailNote";
import { useCsv } from "@/lib/useParty";
import { useHostApi } from "@/lib/host";
import { HOST, HOSTAUTH } from "@/constants/testIds";
import { MakerTop } from "@/components/maker/MakerTop";
import { SharePanel } from "@/components/host/SharePanel";
import { Claims, Counts, GuestList } from "@/components/host/GuestList";

// Old private links keep working; a signed-in host holding one gets the party attached to their account.
const useAttach = (id, key) => {
  const { isLoaded, isSignedIn } = useAuth();
  const hostApi = useHostApi();
  const [state, setState] = useState("idle");
  useEffect(() => {
    if (!isLoaded || !isSignedIn || !key || state !== "idle") return;
    setState("busy");
    hostApi("post", `/my/claim/${id}`, { headers: { "X-Manage-Token": key } }).then(() => setState("done"))
      .catch((e) => setState(e?.response?.status === 409 ? "taken" : "failed"));
  }, [isLoaded, isSignedIn, key, id, state, hostApi]);
  return { state, signedIn: isSignedIn };
};

export default function ManagePage() {
  const { id } = useParams();
  const [params] = useSearchParams();
  const key = params.get("key") || localStorage.getItem(`kk_manage_${id}`);
  useEffect(() => { if (params.get("key")) localStorage.setItem(`kk_manage_${id}`, params.get("key")); }, [id, params]);
  const { state, signedIn } = useAttach(id, key);
  const csv = useCsv();

  const { data, isLoading, isError, error } = useQuery({
    queryKey: ["manage", id, key],
    enabled: !!key && !signedIn,
    refetchInterval: 15000,
    queryFn: async () => (await api.get(`/manage/${id}`, { headers: { "X-Manage-Token": key } })).data,
  });

  if (state === "done") return <Navigate to={`/parties/${id}`} replace />;
  if (!key || isError || state === "failed" || state === "taken") {
    const msg = !key ? "This page needs your private link, or sign in to see your invites."
      : state === "taken" ? "This invite is on another account." : state === "failed" ? "Couldn't open this invite. Try again." : errorText(error);
    return <main className="maker"><MakerTop /><FailNote text={msg} onRetry={key && state !== "taken" ? () => window.location.reload() : null} testId={HOST.error} /></main>;
  }
  if (isLoading || signedIn) return <main className="maker"><MakerTop /><p className="mono-label">loading…</p></main>;

  return (
    <main className="maker fade-in" data-testid={HOST.legacyPage}>
      <MakerTop />
      <h1 className="headline">{data.invite.fields.title} <em>is out</em></h1>
      <p className="keep-case h-when"><span className="g-date">{data.when_label}</span> <span className="mono-label keep-case">{placeLine(data.invite.fields.where, data.invite.fields.area)}</span></p>
      <Link to={`/sign-in?next=${encodeURIComponent(`/manage/${id}`)}`} className="pill pill-ink" data-testid={HOSTAUTH.keepParty}>sign in to keep this invite in my invites</Link>
      <SharePanel invite={data.invite} />
      <Counts counts={data.counts} occasion={data.invite.occasion} />
      <GuestList guests={data.guests} limit={data.invite.fields.plus_ones_max ?? 5} occasion={data.invite.occasion} />
      <Claims bring={data.bring} />
      <button type="button" className="pill" onClick={() => csv(id, { "X-Manage-Token": key })} data-testid={HOST.csv}><FileDown size={15} /> download guest list</button>
    </main>
  );
}
