// Host-only inspiration state for this tab. Reference images never leave the editor flow.
const KEY = "kk_inspo";
let refs = [];

const load = () => {
  try { return JSON.parse(sessionStorage.getItem(KEY)) || null; } catch { return null; }
};

export const inspoStore = {
  getSession: () => load(),
  setSession: (s) => sessionStorage.setItem(KEY, JSON.stringify(s)),
  getRefs: () => refs,
  refUrls: () => {
    const s = load();
    if (!s?.refCount) return [];
    return Array.from({ length: s.refCount }, (_, i) =>
      `${process.env.REACT_APP_BACKEND_URL}/api/inspo/${s.id}/refs/${i}.jpg?token=${encodeURIComponent(s.token)}`);
  },
  setRefs: (r) => { refs = r; },
  clear: () => {
    refs.forEach((r) => r.kind === "upload" && URL.revokeObjectURL(r.url));
    refs = [];
    sessionStorage.removeItem(KEY);
  },
};
