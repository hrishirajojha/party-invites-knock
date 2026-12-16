import { useEffect, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { api } from "@/lib/api";

export const useTemplates = (occasion) =>
  useQuery({
    queryKey: ["templates", occasion],
    queryFn: async () => (await api.get("/templates", { params: { occasion } })).data,
  });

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

export const useOpening = (occasion) =>
  useQuery({
    queryKey: ["opening", occasion],
    queryFn: async () => (await api.get("/openings", { params: { occasion } })).data[0] || null,
  });

export const shareUrl = (id) => `${process.env.REACT_APP_BACKEND_URL}/api/s/${id}`;
export const manageUrl = (id, key) => `${window.location.origin}/manage/${id}?key=${encodeURIComponent(key)}`;

const useDebounced = (value, ms) => {
  const [v, setV] = useState(value);
  useEffect(() => { const t = setTimeout(() => setV(value), ms); return () => clearTimeout(t); }, [value, ms]);
  return v;
};

// The server's fitted layout for the preview; null while typing so the local fit shows instantly.
export const useServerLayout = (body) => {
  const key = JSON.stringify(body);
  const settled = useDebounced(key, 250);
  const { data } = useQuery({
    queryKey: ["layout", settled],
    enabled: !!body,
    staleTime: Infinity,
    retry: false,
    queryFn: async () => (await api.post("/layout", JSON.parse(settled))).data,
  });
  return settled === key ? data : null;
};
