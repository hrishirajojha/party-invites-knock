import { inspoStore } from "@/lib/inspoStore";
import { INSPO } from "@/constants/testIds";

// The host's references, shown only to the host while making the look.
export const RefStrip = ({ label = "your inspiration" }) => {
  const urls = inspoStore.refUrls();
  if (!urls.length) return null;
  return (
    <div className="editor-refs" data-testid={INSPO.editorRefs}>
      <span className="mono-label">{label}</span>
      <div className="ref-row small">{urls.map((u) => <img key={u} src={u} alt="your inspiration" />)}</div>
    </div>
  );
};
