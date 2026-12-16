import { MapPin } from "lucide-react";
import { tileFor } from "@/lib/maps";

export const MapThumb = ({ lat, lng, testId }) => {
  const t = tileFor(lat, lng);
  return (
    <div className="map-thumb" data-testid={testId} role="img" aria-label="map of the spot"
      style={{ backgroundImage: `url(${t.url})`, backgroundPosition: `calc(50% - ${t.fx - 128}px) calc(50% - ${t.fy - 128}px)` }}>
      <MapPin className="map-thumb-pin" size={26} strokeWidth={2.2} />
      <span className="map-thumb-credit">© OpenStreetMap</span>
    </div>
  );
};
