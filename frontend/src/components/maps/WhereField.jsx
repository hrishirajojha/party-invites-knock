import { useEffect, useRef, useState } from "react";
import { Link2, MapPin } from "lucide-react";
import { api } from "@/lib/api";
import { mapsConfig } from "@/lib/maps";
import { MAKER } from "@/constants/testIds";
import { PinMap } from "./PinMap";
import { PlaceConfirm } from "./PlaceConfirm";
import { ShareLinkInput } from "./ShareLinkInput";

const newSession = () => (crypto.randomUUID ? crypto.randomUUID() : String(Date.now()));

// label: each wedding event's place box gets its own id and screen-reader name
export const WhereField = ({ fields, setFields, id = "f-where", label }) => {
  const [on, setOn] = useState(false);
  const [list, setList] = useState([]);
  const [open, setOpen] = useState(false);
  const [pasting, setPasting] = useState(false);
  const [choices, setChoices] = useState([]);  // a typed name that matches several places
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

  // the name and its neighbourhood on the first line; the full address is kept for the line under it
  const pick = async (s) => {
    setList([]); setChoices([]); typed.current = false;
    try {
      const { data } = await api.get(`/maps/place/${encodeURIComponent(s.place_id)}`, { params: { session: session.current } });
      const name = data.name || s.main || s.text;
      const hood = (data.area || "").split(",")[0].trim();
      const where = hood && !name.toLowerCase().includes(hood.toLowerCase()) ? `${name}, ${hood}` : name;
      put({ where: where.slice(0, 200), area: data.area || fields.area, place: data.lat != null
        ? { lat: data.lat, lng: data.lng, place_id: data.place_id, name: name.slice(0, 120), address: (data.address || "").slice(0, 300) } : null });
    } catch { put({ where: s.text.slice(0, 200), place: null }); off(); }
    session.current = newSession();
  };
  // a typed name with no pick: if Google knows several places by that name, ask which one
  const checkName = () => {
    const q = fields.where.trim();
    if (!on || fields.place || q.length < 3) return;
    api.get("/maps/suggest", { params: { q, session: session.current } }).then((r) => {
      const key = q.toLowerCase().split(",")[0].replace(/\s+/g, "");
      const same = r.data.filter((x) => (x.main || x.text).toLowerCase().replace(/\s+/g, "").includes(key));
      setChoices(same.length > 1 ? same : []);
    }).catch(() => {});
  };
  const fromLink = (d) => {
    setPasting(false); setChoices([]);
    put({ where: (fields.where.trim() || d.name || "").slice(0, 200), place: { link: d.link, name: (d.name || "").slice(0, 120), lat: d.lat ?? null, lng: d.lng ?? null, place_id: null, address: "" } });
  };
  const use = (s) => { setOpen(false); put({ where: (fields.where.trim() || s.address || "").slice(0, 200), area: s.area || fields.area,
    place: { lat: s.lat, lng: s.lng, place_id: null, name: "", address: (s.address || "").slice(0, 300) } }); };

  return (
    <div className="where-field">
      <div className="where-input">
        <input id={id} aria-label={label} className="ink-input" value={fields.where} maxLength={200} placeholder="flat 4, 12 lime street"
          autoComplete="off" data-testid={MAKER.where} onFocus={wake} onBlur={() => setTimeout(checkName, 250)}
          onChange={(e) => { typed.current = true; setChoices([]); put({ where: e.target.value, place: fields.place?.link ? fields.place : null }); }} />
        {list.length > 0 && (
          <ul className="where-suggest" role="listbox" data-testid={MAKER.whereSuggest}>
            {list.map((s, i) => (
              <li key={s.place_id}><button type="button" role="option" aria-selected="false" onClick={() => pick(s)} data-testid={MAKER.whereSuggestItem(i)}>{s.text}</button></li>
            ))}
          </ul>
        )}
      </div>
      {choices.length > 1 && !fields.place && (
        <div className="where-ambiguous" role="group" data-testid={MAKER.ambiguous}>
          <p>there are a few places with this name, pick the right one</p>
          <ul>{choices.map((c, i) => (
            <li key={c.place_id}><button type="button" onClick={() => pick(c)} data-testid={MAKER.ambiguousItem(i)}>
              <strong>{c.main || c.text}</strong>{c.secondary && <span>{c.secondary}</span>}
            </button></li>
          ))}</ul>
        </div>
      )}
      {!open && !pasting && !fields.place && (
        <div className="s-row">
          {on && <button type="button" className="map-btn where-map-btn" onClick={() => { setList([]); setOpen(true); }} data-testid={MAKER.whereMapBtn}>
            <MapPin size={14} /> pick the spot on a map
          </button>}
          <button type="button" className="map-btn" onClick={() => { setList([]); setPasting(true); }} data-testid={MAKER.shareBtn}>
            <Link2 size={14} /> paste a <span className="keep-case">Google Maps</span> link
          </button>
        </div>
      )}
      {pasting && <ShareLinkInput onPlace={fromLink} onCancel={() => setPasting(false)} />}
      {open && <PinMap address={fields.where} place={fields.place} onUse={use} onCancel={() => setOpen(false)} onFail={off} />}
      {!open && !pasting && <PlaceConfirm fields={fields} onChange={() => put({ place: null })} />}
      <label className="where-area">
        <span>area guests see before they RSVP</span>
        <input className="ink-input" value={fields.area} maxLength={80} placeholder="e.g. Indiranagar, Bengaluru"
          onChange={(e) => put({ area: e.target.value })} data-testid={MAKER.whereArea} />
      </label>
    </div>
  );
};
