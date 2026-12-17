import { useEffect } from "react";
import { Outlet } from "react-router-dom";
import { api } from "@/lib/api";

const BASE = `${process.env.REACT_APP_BACKEND_URL}/api/bg`;
const SIZES = { "--bg-t780": ["tall", 780], "--bg-t1080": ["tall", 1080], "--bg-w1280": ["wide", 1280], "--bg-w1920": ["wide", 1920] };

// The maker screens sit on the approved brushed-pearl background; guest invites and the studio keep their own.
export const PearlLayout = () => {
  useEffect(() => {
    const body = document.body;
    body.classList.add("pearl");
    // review only: ?bg=<id> previews a background before it's approved, ?sel=gold shows the gold selected state
    const q = new URLSearchParams(window.location.search);
    ["bg", "sel"].forEach((k) => { if (q.get(k)) sessionStorage.setItem(`review-${k}`, q.get(k)); });
    if (sessionStorage.getItem("review-sel") === "gold") body.classList.add("sel-gold");
    const preview = sessionStorage.getItem("review-bg");
    (preview ? api.get(`/studio/background-preview/${preview}`) : api.get("/background")).then(({ data }) => {
      if (!data.id) return;
      Object.entries(SIZES).forEach(([k, [shape, w]]) =>
        body.style.setProperty(k, `url("${BASE}/${data.id}/${shape}/${w}.jpg?v=${data[shape]}")`));
      body.classList.add("pearl-art");
    }).catch(() => {});
    return () => { body.classList.remove("pearl", "pearl-art", "sel-gold"); Object.keys(SIZES).forEach((k) => body.style.removeProperty(k)); };
  }, []);
  return <Outlet />;
};
