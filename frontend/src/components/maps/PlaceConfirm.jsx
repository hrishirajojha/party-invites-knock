import { useEffect, useState } from "react";
import { ExternalLink } from "lucide-react";
import { api } from "@/lib/api";
import { MAKER } from "@/constants/testIds";
import { MapThumb } from "./MapThumb";

// What guests will get after "I'm in": the place, its full address, and the exact link the button opens.
export const PlaceConfirm = ({ fields, onChange }) => {
  const [url, setUrl] = useState("");
  const p = fields.place;
  const where = fields.where.trim();
  useEffect(() => {
    if (!where && !p?.link) return setUrl("");
    const params = { where, area: fields.area, ...(p ? { place_id: p.place_id || "", link: p.link || "", ...(p.lat != null ? { lat: p.lat, lng: p.lng } : {}) } : {}) };
    const t = setTimeout(() => api.get("/maps/open", { params }).then((r) => setUrl(r.data.url)).catch(() => setUrl("")), 250);
    return () => clearTimeout(t);
  }, [where, fields.area, p]);
  if (!where && !p) return null;
  const address = (p?.address || "").replace(/, India$/, "") || (fields.area && !where.toLowerCase().includes(fields.area.toLowerCase()) ? fields.area : "");
  const how = p?.link ? "your Google Maps link" : p?.place_id ? "this exact place on Google Maps" : p ? "the pin you dropped" : "a Google Maps search for what you typed";
  return (
    <div className="place-confirm" data-testid={MAKER.placeConfirm}>
      {p?.lat != null && <MapThumb lat={p.lat} lng={p.lng} testId={MAKER.whereThumb} />}
      <div className="place-confirm-text">
        <strong data-testid={MAKER.placeName}>{where || p?.name || "your Google Maps link"}</strong>
        {address && <span data-testid={MAKER.placeAddress}>{address}</span>}
        <span className="mono-label">guests get {how}</span>
        <div className="s-row">
          {url && <a className="pill" href={url} target="_blank" rel="noopener noreferrer" data-testid={MAKER.placeTest}><ExternalLink size={14} /> test this link</a>}
          {p && onChange && <button type="button" className="link-btn" onClick={onChange} data-testid={MAKER.whereChange}>change</button>}
        </div>
      </div>
    </div>
  );
};
