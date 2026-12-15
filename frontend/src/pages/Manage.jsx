import { useEffect } from "react";
import { useParams, useSearchParams } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { FileDown } from "lucide-react";
import { toast } from "sonner";
import { api, errorText } from "@/lib/api";
import { HOST } from "@/constants/testIds";
import { MakerTop } from "@/components/maker/MakerTop";
import { SharePanel } from "@/components/host/SharePanel";
import { Claims, Counts, GuestList } from "@/components/host/GuestList";

const downloadCsv = async (id, key) => {
  try {
    const { data } = await api.get(`/manage/${id}/guests.csv`, { headers: { "X-Manage-Token": key }, responseType: "blob" });
    const url = URL.createObjectURL(data);
    const a = Object.assign(document.createElement("a"), { href: url, download: `guests-${id}.csv` });
    a.click();
    URL.revokeObjectURL(url);
  } catch (e) { toast.error(errorText(e)); }
};

export default function ManagePage() {
  const { id } = useParams();
  const [params] = useSearchParams();
  const key = params.get("key") || localStorage.getItem(`kk_manage_${id}`);
  useEffect(() => { if (params.get("key")) localStorage.setItem(`kk_manage_${id}`, params.get("key")); }, [id, params]);

  const { data, isLoading, isError, error } = useQuery({
    queryKey: ["manage", id, key],
    enabled: !!key,
    refetchInterval: 15000,
    queryFn: async () => (await api.get(`/manage/${id}`, { headers: { "X-Manage-Token": key } })).data,
  });

  if (!key || isError) {
    return <main className="maker"><MakerTop /><p className="form-error" data-testid={HOST.error}>{key ? errorText(error) : "This page needs your private link."}</p></main>;
  }
  if (isLoading) return <main className="maker"><MakerTop /><p className="mono-label">loading…</p></main>;

  return (
    <main className="maker fade-in" data-testid={HOST.page}>
      <MakerTop />
      <h1 className="headline">{data.invite.fields.title} <em>is out</em></h1>
      <p className="mono-label keep-case h-when">{data.when_label} · {data.invite.fields.where}</p>
      <SharePanel invite={data.invite} manageKey={key} />
      <Counts counts={data.counts} />
      <GuestList guests={data.guests} />
      <Claims bring={data.bring} />
      <button type="button" className="pill" onClick={() => downloadCsv(id, key)} data-testid={HOST.csv}><FileDown size={15} /> export guest list (csv)</button>
    </main>
  );
}
