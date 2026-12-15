import { artUrl } from "@/lib/api";

// 9:16 frame: the generated artwork, or a plain pending panel. Never a drawn stand-in.
export const ArtFrame = ({ template, testId, pendingTestId, children }) => {
  const src = artUrl(template.image_url);
  return (
    <div className="art-frame" data-testid={testId}>
      {src ? (
        <img className="art-img" src={src} alt={`${template.name} artwork`} draggable={false} />
      ) : (
        <div className="art-pending" data-testid={pendingTestId}>
          <span className="mono-label">artwork pending</span>
        </div>
      )}
      {children}
    </div>
  );
};
