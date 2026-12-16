import { MapPin } from "lucide-react";
import { tileFor } from "@/lib/maps";

export const MapThumb = ({ lat, lng, testId }) => {
  const t = tileFor(lat, lng);
  return (
    <div className="map-thumb" data-testid={testId} role="img" aria-label="map of the spot">
      <div className="map-thumb-grid" style={{ left: `calc(50% - ${t.fx + 256}px)`, top: `calc(50% - ${t.fy + 256}px)` }}>
        {t.tiles.map((tile) => (
          <img key={tile.key} src={tile.url} alt="" draggable="false" style={{ left: (tile.dx + 1) * 256, top: (tile.dy + 1) * 256 }} />
        ))}
      </div>
      <MapPin className="map-thumb-pin" size={26} strokeWidth={2.2} />
      <span className="map-thumb-credit">© OpenStreetMap</span>
    </div>
  );
};
