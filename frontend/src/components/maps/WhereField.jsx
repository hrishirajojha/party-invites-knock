import { useEffect, useRef, useState } from "react";
import { MapPin } from "lucide-react";
import { api } from "@/lib/api";
import { mapsConfig } from "@/lib/maps";
import { MAKER } from "@/constants/testIds";
import { PinMap } from "./PinMap";
import { MapThumb } from "./MapThumb";

const newSession = () => (crypto.randomUUID ? crypto.randomUUID() : String(Date.now()));

export const WhereField = ({ fields, setFields }) => {
  const [on, setOn] = useState(false);
  const [list, setList] = useState([]);
  const [open, setOpen] = useState(false);
  const session = useRef(newSession());
  const typed = useRef(false);
  const put = (patch) => setFields((f) => ({ ...f, ...patch }));
  const off = () => { setOn(false); setList([]); setOpen(false); };
  const wake = () => mapsConfig().then((c) => setOn(!!c.enabled));

  useEffect(() => {
    const q = fields.where.trim();
    if (!on || !typed.current || q.length < 3) return setList([]);
    const t = setTimeout(() => api.get("/maps/suggest", { params: { q, session: session.current } })
      .then((r) => setList(r.data)).catch(off), 300);
    return () => clearTimeout(t);
  }, [fields.where, on]);

  const pick = async (s) => {
    setList([]); typed.current = false;
    try {
      const { data } = await api.get(`/maps/place/${encodeURIComponent(s.place_id)}`, { params: { session: session.current } });
      put({ where: (data.address || s.text).slice(0, 200), area: data.area || fields.area, place: data.lat != null ? { lat: data.lat, lng: data.lng, place_id: data.place_id } : null });
    } catch { put({ where: s.text.slice(0, 200), place: null }); off(); }
    session.current = newSession();
  };
  const use = (s) => { setOpen(false); put({ where: (s.address || fields.where).slice(0, 200), area: s.area || fields.area, place: { lat: s.lat, lng: s.lng, place_id: s.place_id || null } }); };

  return (
    <div className="where-field">
      <div className="where-input">
        <input id="f-where" className="ink-input" value={fields.where} maxLength={200} placeholder="flat 4, 12 lime street"
          autoComplete="off" data-testid={MAKER.where} onFocus={wake}
          onChange={(e) => { typed.current = true; put({ where: e.target.value, place: null }); }} />
        {list.length > 0 && (
          <ul className="where-suggest" role="listbox" data-testid={MAKER.whereSuggest}>
            {list.map((s, i) => (
              <li key={s.place_id}><button type="button" role="option" aria-selected="false" onClick={() => pick(s)} data-testid={MAKER.whereSuggestItem(i)}>{s.text}</button></li>
            ))}
          </ul>
        )}
      </div>
      {on && !open && !fields.place && (
        <button type="button" className="map-btn where-map-btn" onClick={() => { setList([]); setOpen(true); }} data-testid={MAKER.whereMapBtn}>
          <MapPin size={14} /> pick the spot on a map
        </button>
      )}
      {open && <PinMap address={fields.where} place={fields.place} onUse={use} onCancel={() => setOpen(false)} onFail={off} />}
      {fields.place && !open && (
        <div className="where-picked">
          <MapThumb lat={fields.place.lat} lng={fields.place.lng} testId={MAKER.whereThumb} />
          {on && <button type="button" className="link-btn" onClick={() => setOpen(true)} data-testid={MAKER.whereChange}>change</button>}
        </div>
      )}
      <label className="where-area">
        <span>area guests see before they RSVP</span>
        <input className="ink-input" value={fields.area} maxLength={80} placeholder="e.g. Indiranagar, Bengaluru"
          onChange={(e) => put({ area: e.target.value })} data-testid={MAKER.whereArea} />
      </label>
    </div>
  );
};
