import { api } from "@/lib/api";

// Loaded only when the host starts on the "where" field; any failure turns the extras off.
let config = null;
export const mapsConfig = () => {
  if (!config) config = api.get("/maps/config").then((r) => r.data).catch(() => ({ enabled: false }));
  return config;
};

let script = null;
export const loadMapsJs = async () => {
  const { key, enabled } = await mapsConfig();
  if (!enabled) throw new Error("maps off");
  if (window.google?.maps?.Map) return window.google.maps;
  if (!script) {
    script = new Promise((resolve, reject) => {
      const s = document.createElement("script");
      s.src = `https://maps.googleapis.com/maps/api/js?key=${encodeURIComponent(key)}&v=weekly`;
      s.async = true;
      s.onload = () => (window.google?.maps ? resolve(window.google.maps) : reject(new Error("maps off")));
      s.onerror = () => reject(new Error("maps off"));
      window.gm_authFailure = () => reject(new Error("maps off"));
      document.head.appendChild(s);
    });
  }
  return script;
};

// A key-free OpenStreetMap tile centred on the spot, for the small thumbnail.
export const tileFor = (lat, lng, z = 16) => {
  const n = 2 ** z;
  const x = ((lng + 180) / 360) * n;
  const r = (lat * Math.PI) / 180;
  const y = ((1 - Math.log(Math.tan(r) + 1 / Math.cos(r)) / Math.PI) / 2) * n;
  const tx = Math.floor(x), ty = Math.floor(y);
  const tiles = [-1, 0, 1].flatMap((dy) => [-1, 0, 1].map((dx) => ({ key: `${dx}${dy}`, dx, dy,
    url: `https://tile.openstreetmap.org/${z}/${(tx + dx + n) % n}/${ty + dy}.png` })));
  return { tiles, fx: (x % 1) * 256, fy: (y % 1) * 256 };
};
