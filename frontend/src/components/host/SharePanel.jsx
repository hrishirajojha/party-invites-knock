import { useState } from "react";
import { Copy, Download, ExternalLink, MessageCircle } from "lucide-react";
import { toast } from "sonner";
import { copyText } from "@/lib/format";
import { manageUrl, shareUrl } from "@/lib/queries";
import { HOST } from "@/constants/testIds";

const copy = async (text, what) => {
  try { await copyText(text); toast.success(`${what} copied`); } catch { toast.error("Couldn't copy. Select the link and copy it."); }
};

export const SharePanel = ({ invite, manageKey }) => {
  const [qr, setQr] = useState(true);
  const link = shareUrl(invite.id);
  const wa = `https://wa.me/?text=${encodeURIComponent(`${invite.fields.title}. you're invited, tap to open: ${link}`)}`;
  const priv = manageUrl(invite.id, manageKey);
  return (
    <section className="h-share">
      <span className="mono-label">your invite link</span>
      <div className="link-box" data-testid={HOST.shareLink}>{link}</div>
      <div className="s-row">
        <button type="button" className="pill pill-ink" onClick={() => copy(link, "Link")} data-testid={HOST.copyLink}><Copy size={15} /> copy link</button>
        <a className="pill" href={wa} target="_blank" rel="noopener noreferrer" data-testid={HOST.whatsapp}><MessageCircle size={15} /> whatsapp</a>
        <a className="pill" href={`${process.env.REACT_APP_BACKEND_URL}/api/invites/${invite.id}/image.jpg?qr=${qr ? 1 : 0}`} download data-testid={HOST.download}><Download size={15} /> tall image</a>
        <a className="pill" href={`/i/${invite.id}`} target="_blank" rel="noopener noreferrer" data-testid={HOST.openGuest}><ExternalLink size={15} /> open as a guest</a>
      </div>
      <button type="button" role="switch" aria-checked={qr} className={`toggle ${qr ? "is-on" : ""}`} onClick={() => setQr(!qr)} data-testid={HOST.qrSwitch}>
        <span className="toggle-dot" /> QR code on the tall image
      </button>
      <div className="h-private">
        <span className="mono-label">your private guest list link. save it, it's the only way back here</span>
        <div className="link-box is-private" data-testid={HOST.manageLink}>{priv}</div>
        <button type="button" className="pill" onClick={() => copy(priv, "Private link")} data-testid={HOST.copyManage}><Copy size={15} /> copy private link</button>
      </div>
    </section>
  );
};
