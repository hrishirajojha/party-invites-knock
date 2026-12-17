import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Copy, Download, ExternalLink, Loader2, MessageCircle } from "lucide-react";
import { api } from "@/lib/api";
import { toast } from "sonner";
import { copyText } from "@/lib/format";
import { shareUrl } from "@/lib/queries";
import { HOST } from "@/constants/testIds";

const copy = async (text, what) => {
  try { await copyText(text); toast.success(`${what} copied`); } catch { toast.error("Couldn't copy. Select the link and copy it."); }
};

export const SharePanel = ({ invite }) => {
  const [qr, setQr] = useState(true);
  // the image is made in the background after saving; only this button waits for it
  const { data: img } = useQuery({
    queryKey: ["image-ready", invite.id],
    queryFn: async () => (await api.get(`/invites/${invite.id}/image-ready`)).data,
    refetchInterval: (q) => (q.state.data?.ready ? false : 1000),
  });
  const ready = !!img?.ready;
  const link = shareUrl(invite.id);
  const wa = `https://wa.me/?text=${encodeURIComponent(`${invite.fields.title}. you're invited, tap to open: ${link}`)}`;
  return (
    <section className="h-share">
      <span className="mono-label">your invite link</span>
      <div className="link-box" data-testid={HOST.shareLink}>{link}</div>
      <div className="s-row">
        <button type="button" className="pill pill-ink" onClick={() => copy(link, "Link")} data-testid={HOST.copyLink}><Copy size={15} /> copy link</button>
        <a className="pill" href={wa} target="_blank" rel="noopener noreferrer" data-testid={HOST.whatsapp}><MessageCircle size={15} /> whatsapp</a>
        {ready
          ? <a className="pill" href={`${process.env.REACT_APP_BACKEND_URL}/api/invites/${invite.id}/image.jpg?qr=${qr ? 1 : 0}`} download data-testid={HOST.download}><Download size={15} /> tall image</a>
          : <span className="pill is-preparing" aria-disabled="true" data-preparing="1" data-testid={HOST.download}><Loader2 size={15} className="spin" /> preparing your image</span>}
        <a className="pill" href={`/i/${invite.id}`} target="_blank" rel="noopener noreferrer" data-testid={HOST.openGuest}><ExternalLink size={15} /> open as a guest</a>
      </div>
      <button type="button" role="switch" aria-checked={qr} className={`toggle ${qr ? "is-on" : ""}`} onClick={() => setQr(!qr)} data-testid={HOST.qrSwitch}>
        <span className="toggle-dot" /> QR code on the tall image
      </button>
    </section>
  );
};
