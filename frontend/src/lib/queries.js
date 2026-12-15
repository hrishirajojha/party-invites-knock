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
