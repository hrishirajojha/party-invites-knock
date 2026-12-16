import { useCallback } from "react";
import { useAuth } from "@clerk/react";
import { api } from "@/lib/api";

// Host calls carry the Clerk session; guests never use this.
export const useHostApi = () => {
  const { getToken } = useAuth();
  return useCallback(async (method, url, opts = {}) => {
    const token = await getToken();
    return api.request({ method, url, ...opts, headers: { ...(opts.headers || {}), Authorization: `Bearer ${token}` } });
  }, [getToken]);
};

export const safeNext = (next) => (next && next.startsWith("/") && !next.startsWith("//") ? next : "/parties");

const DRAFT = (id) => `kk_draft_${id}`;
export const draftStore = {
  save: (id, draft) => sessionStorage.setItem(DRAFT(id), JSON.stringify(draft)),
  load: (id) => { try { return JSON.parse(sessionStorage.getItem(DRAFT(id))); } catch { return null; } },
  clear: (id) => sessionStorage.removeItem(DRAFT(id)),
};
