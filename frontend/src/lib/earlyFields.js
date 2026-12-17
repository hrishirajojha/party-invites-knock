// the party name and tagline typed while the looks are being painted, carried into the editor
const KEY = "kk_early_fields";
export const earlyFields = {
  get: () => { try { return JSON.parse(sessionStorage.getItem(KEY)) || {}; } catch { return {}; } },
  set: (f) => sessionStorage.setItem(KEY, JSON.stringify(f)),
  clear: () => sessionStorage.removeItem(KEY),
};
