import { useEffect, useRef, useState } from "react";
import { Loader2 } from "lucide-react";
import { api } from "@/lib/api";
import { loadMapsJs } from "@/lib/maps";
import { MAKER } from "@/constants/testIds";

const CITY = { lat: 12.9716, lng: 77.5946 };

const startAt = (gm, address, place) => new Promise((resolve) => {
  if (place) return resolve({ center: place, zoom: 17 });
  const here = () => navigator.geolocation
    ? navigator.geolocation.getCurrentPosition((p) => resolve({ center: { lat: p.coords.latitude, lng: p.coords.longitude }, zoom: 13 }),
      () => resolve({ center: CITY, zoom: 12 }), { timeout: 4000 })
    : resolve({ center: CITY, zoom: 12 });
  if (!address.trim()) return here();
  new gm.Geocoder().geocode({ address }, (res, status) => (status === "OK" ? resolve({ center: res[0].geometry.location.toJSON(), zoom: 17 }) : here()));
});

// In-page map with a draggable pin; dragging re-reads the address under the pin.
export const PinMap = ({ address, place, onUse, onCancel, onFail }) => {
  const box = useRef(null);
  const [spot, setSpot] = useState(null);
  const [busy, setBusy] = useState(true);

  useEffect(() => {
    let live = true;
    const read = async (pos) => {
      setBusy(true);
      try { const { data } = await api.get("/maps/reverse", { params: pos }); if (live) setSpot({ ...data, ...pos }); }
      catch { if (live) setSpot((s) => ({ ...(s || {}), ...pos })); }
      finally { if (live) setBusy(false); }
    };
    loadMapsJs().then(async (gm) => {
      const { center, zoom } = await startAt(gm, address, place);
      if (!live || !box.current) return;
      const map = new gm.Map(box.current, { center, zoom, disableDefaultUI: true, zoomControl: true, gestureHandling: "greedy", clickableIcons: false });
      const pin = new gm.Marker({ position: center, map, draggable: true, title: "drag to the door" });
      pin.addListener("dragend", () => read(pin.getPosition().toJSON()));
      map.addListener("click", (e) => { pin.setPosition(e.latLng); read(e.latLng.toJSON()); });
      if (place) { setSpot({ ...place, address }); setBusy(false); } else read(center);
    }).catch(() => live && onFail());
    return () => { live = false; };
  }, []); // eslint-disable-line react-hooks/exhaustive-deps

  return (
    <div className="pin-map" data-testid={MAKER.pinMap}>
      <div ref={box} className="pin-map-canvas" data-testid={MAKER.pinMapCanvas} />
      <p className="pin-map-addr" data-testid={MAKER.pinMapAddress}>
        {busy ? <><Loader2 size={14} className="spin" /> finding the address…</> : spot?.address || "drag the pin to the door"}
      </p>
      <div className="pin-map-actions">
        <button type="button" className="map-btn" onClick={onCancel} data-testid={MAKER.pinMapCancel}>cancel</button>
        <button type="button" className="map-btn is-main" disabled={!spot || busy} onClick={() => onUse(spot)} data-testid={MAKER.pinMapUse}>use this spot</button>
      </div>
    </div>
  );
};
