import { artUrl } from "@/lib/api";
import { Img } from "@/components/common/Img";

// 9:16 frame: the generated artwork, or a plain pending panel. Never a drawn stand-in.
export const ArtFrame = ({ template, testId, pendingTestId, thumb = false, children }) => {
  const src = artUrl(thumb ? template.thumb_url : template.image_url);
  return (
    <div className="art-frame" data-testid={testId}>
      {src ? (
        <Img key={src} className="art-img" src={src} alt={`${template.name} artwork`} draggable={false}
          loading={thumb ? "lazy" : undefined} decoding="async" width={thumb ? 400 : 1080} height={thumb ? 711 : 1920} />
      ) : (
        <div className="art-pending" data-testid={pendingTestId}>
          <span className="mono-label">artwork pending</span>
        </div>
      )}
      {children}
    </div>
  );
};
