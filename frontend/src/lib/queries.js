import { OCCASIONS } from "@/config/occasions";
import { useCallback, useEffect, useRef, useState } from "react";
import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { api } from "@/lib/api";

export const useTemplates = (occasion, filter = {}) =>
  useQuery({
    queryKey: ["templates", occasion, filter.group || ""],
    queryFn: async () => (await api.get("/templates", { params: { occasion, group: filter.group } })).data,
    enabled: filter.enabled !== false,
  });

export const useSeasons = (on = true) =>
  useQuery({ queryKey: ["seasons"], queryFn: async () => (await api.get("/seasons")).data, enabled: on });

export const useLook = (id) =>
  useQuery({
    queryKey: ["look", id],
    enabled: !!id,
    retry: false,
    queryFn: async () => (await api.get(`/looks/${id}`)).data,
  });

export const useLookStyle = (id) =>
  useQuery({
    queryKey: ["look-style", id],
    enabled: !!id,
    retry: false,
    staleTime: Infinity,
    queryFn: async () => (await api.get(`/looks/${id}/style`)).data,
  });

export const useOpening = (occasion, group) =>
  useQuery({
    queryKey: ["opening", occasion, group || ""],
    queryFn: async () => (await api.get("/openings", { params: { occasion, group } })).data[0] || null,
  });

// each home card's approved printed tile; ?patterns=preview shows the ones awaiting approval
export const useCardPatterns = () => {
  const preview = new URLSearchParams(window.location.search).get("patterns") === "preview";
  return useQuery({ queryKey: ["card-patterns", preview], queryFn: async () => (await api.get("/patterns", { params: preview ? { preview: 1 } : {} })).data, staleTime: 300000 }).data || {};
};

// the home cards: each occasion's opening (seasonal: the kind in season now) and the season kind
export const useHomeOpenings = () => {
  const { data: seasons } = useSeasons();
  const ids = ["birthday", "house_party", "outdoor_party", "indian_wedding", "us_wedding"];
  const per = ids.map((id) => useOpening(id).data); // eslint-disable-line react-hooks/rules-of-hooks
  const now = new Date(), m = now.getMonth() + 1, d = now.getDate();
  const kind = m === 12 && d <= 26 ? "christmas" : (m === 12 || (m === 1 && d === 1)) ? "new_year" : seasons?.[0]?.id;
  const seasonal = useOpening("seasonal_party", kind).data;
  return { kind, openings: Object.fromEntries([...ids.map((id, i) => [id, per[i]]), ["seasonal_party", kind ? seasonal : null]]) };
};

// an occasion that needs its opening shows as "coming soon" until that opening is approved
// the weddings open once at least 4 of their looks are approved
export const useLiveOccasions = () => {
  const { data: cake, isLoading } = useOpening("birthday");
  const iw = useTemplates("indian_wedding");
  const us = useTemplates("us_wedding");
  const looks = { indian_wedding: iw.data, us_wedding: us.data };
  const live = (o) => (o.needsOpening ? !!cake : o.needsLooks ? (looks[o.id]?.length || 0) >= o.needsLooks : o.live);
  return { occasions: OCCASIONS.map((o) => ({ ...o, live: live(o) })), checking: isLoading || iw.isLoading || us.isLoading };
};

export const shareUrl = (id) => `${process.env.REACT_APP_BACKEND_URL}/api/s/${id}`;
export const manageUrl = (id, key) => `${window.location.origin}/manage/${id}?key=${encodeURIComponent(key)}`;

const useDebounced = (value, ms) => {
  const [v, setV] = useState(value);
  useEffect(() => { const t = setTimeout(() => setV(value), ms); return () => clearTimeout(t); }, [value, ms]);
  return v;
};

// The server's fitted layout (the same one the download uses) for every frame, so the preview never swaps layouts.
// While a new one is on its way the last one stays up.
export const useServerLayout = (body) => {
  const key = JSON.stringify(body);
  const settled = useDebounced(key, 40);
  const { data } = useQuery({
    queryKey: ["layout", settled],
    enabled: !!body && settled !== "null",
    staleTime: Infinity,
    retry: false,
    placeholderData: keepPreviousData,
    queryFn: async () => (await api.post("/layout", JSON.parse(settled))).data,
  });
  return data || null;
};

// Reads contrast and busyness behind the text box at slider values; throttled while dragging, latest answer wins.
export const useSpot = (lookId) => {
  const [spot, setSpot] = useState(null);
  const seq = useRef(0), last = useRef(0), timer = useRef(null), pending = useRef(null);
  const fetchNow = useCallback(async (x, y) => {
    const n = ++seq.current;
    last.current = Date.now();
    try {
      const { data } = await api.post(`/looks/${lookId}/spot`, { x, y });
      if (n === seq.current) setSpot(data);
    } catch { /* keep the last reading */ }
  }, [lookId]);
  const request = useCallback((x, y, now = false) => {
    pending.current = [x, y];
    if (now) { clearTimeout(timer.current); timer.current = null; fetchNow(x, y); return; }
    const wait = 160 - (Date.now() - last.current);
    if (wait <= 0) fetchNow(x, y);
    else if (!timer.current) timer.current = setTimeout(() => { timer.current = null; fetchNow(...pending.current); }, wait);
  }, [fetchNow]);
  useEffect(() => () => clearTimeout(timer.current), []);
  return [spot, request];
};
