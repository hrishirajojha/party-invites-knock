import { useEffect, useRef, useState } from "react";
import { CoverHero } from "@/components/guest/CoverHero";
import { useParams } from "react-router-dom";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { api, errorText } from "@/lib/api";
import { FailNote } from "@/components/FailNote";
import { HIDDEN_WHERE } from "@/config/occasions";
import { GUEST } from "@/constants/testIds";
import { ArtFrame } from "@/components/invite/ArtFrame";
import { InviteText } from "@/components/invite/InviteText";
import { lazy, Suspense, useMemo } from "react";
import { ClosedCard } from "@/components/guest/ClosedCard";

// only this invite's kind of opening is downloaded
const OPENINGS = {
  door: () => import("@/components/guest/DoorOpening").then((m) => ({ default: m.DoorOpening })),
  cake: () => import("@/components/guest/CakeOpening").then((m) => ({ default: m.CakeOpening })),
  pair: () => import("@/components/guest/PairOpening").then((m) => ({ default: m.PairOpening })),
};
const DoorOpening = lazy(OPENINGS.door), CakeOpening = lazy(OPENINGS.cake), PairOpening = lazy(OPENINGS.pair);
const kindOf = (o) => (o.cake ? "cake" : o.corners ? "door" : "pair");
// everything below the invite (details, song, RSVP): fetched while the guest looks at the closed door
const loadBody = () => import("@/components/guest/GuestBody");
const GuestBody = lazy(loadBody);
// the opening and the invite never show wider than a phone column (430px), so a compressed 828px copy is sharp on every screen
const phone = (u) => (u ? `${u}${u.includes("?") ? "&" : "?"}w=828` : u);
import { SoundToggle } from "@/components/guest/SoundToggle";
import { prepareSong, releaseSong, songFromTap, useSongReady } from "@/lib/songPlayer";
import { useDecoded } from "@/lib/decode";
import { artUrl } from "@/lib/api";

const useWide = () => {
  const q = "(min-width: 640px)";
  const [w, setW] = useState(() => window.matchMedia(q).matches);
  useEffect(() => { const m = window.matchMedia(q); const on = () => setW(m.matches); m.addEventListener("change", on); return () => m.removeEventListener("change", on); }, []);
  return w;
};

const tokenKey = (id) => `kk_guest_${id}`;

const Card = ({ inv }) => (
  <ArtFrame template={inv.template}>
    <InviteText template={inv.template} variantIndex={inv.variant} layout={inv.layout}
      content={{ title: inv.title, line: inv.line, when: inv.when_label, where: inv.where || HIDDEN_WHERE }} />
  </ArtFrame>
);

export default function GuestPage() {
  const { id } = useParams();
  const qc = useQueryClient();
  const [token, setToken] = useState(() => localStorage.getItem(tokenKey(id)));
  const [opened, setOpened] = useState(false);
  const [scrolled, setScrolled] = useState(false);
  const [startLeft, setStartLeft] = useState(null);
  const wide = useWide();
  const body = useRef(null);
  const songCard = useRef(null);
  useEffect(() => {
    const on = () => setScrolled(window.scrollY > 24);
    window.addEventListener("scroll", on, { passive: true });
    return () => window.removeEventListener("scroll", on);
  }, []);
  const { data: raw, isLoading, isError, error, refetch } = useQuery({
    queryKey: ["invite", id, token],
    queryFn: async () => (await api.get(`/invites/${id}`, { headers: token ? { "X-Guest-Token": token } : {} })).data,
  });
  const inv = useMemo(() => raw && {
    ...raw, template: raw.template && { ...raw.template, image_url: phone(raw.template.image_url) },
    opening: raw.opening && { ...raw.opening, image_url: phone(raw.opening.image_url), out_url: phone(raw.opening.out_url) },
  }, [raw]);
  // a YouTube song is loaded and cued as soon as the invite arrives, so the opening tap can start it
  const ytSong = inv?.song?.provider === "youtube" && inv.song.video_id ? inv.song : null;
  useEffect(() => releaseSong, []);
  // the opening's pictures and the invite itself, fetched and decoded before the guest may tap, so the open never shows a blank frame
  const pictures = inv ? [inv.opening?.image_url, inv.opening?.out_url, inv.template?.image_url].filter(Boolean).map(artUrl) : [];
  useEffect(() => { if (inv?.opening) OPENINGS[kindOf(inv.opening)](); }, [inv?.opening?.image_url]); // eslint-disable-line react-hooks/exhaustive-deps
  const first = useDecoded(pictures.slice(0, 1));  // the closed picture first: the loading screen stays until it is whole
  const pics = useDecoded(pictures, first);  // then the open picture and the invite
  // the YouTube player (a large download) starts once the pictures are in, so it never slows the opening
  useEffect(() => { if (ytSong && pics) prepareSong(ytSong); }, [ytSong?.video_id, pics]); // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => {
    const boot = document.getElementById("boot");
    if (boot && inv) boot.style.background = inv.theme?.deep || inv.bg;
    if (first || isError || (inv && !inv.opening)) { window.hideBoot?.(); if (inv) loadBody(); }
  }, [first, isError, inv]);
  const songReady = useSongReady(!!ytSong, pics);
  const ready = pics && songReady;

  const saved = ({ guest_token, ...payload }) => {
    localStorage.setItem(tokenKey(id), guest_token);
    qc.setQueryData(["invite", id, guest_token], payload);
    setToken(guest_token);
  };

  if (isLoading) return <div className="guest-bg"><div className="phone"><p className="mono-label g-pad">opening…</p></div></div>;
  if (isError) return <div className="guest-bg"><div className="phone">{error?.response?.status === 404 ? <p className="form-error g-pad" data-testid="guest-missing">This invite isn't here any more.</p> : <FailNote className="g-pad" text={errorText(error)} onRetry={() => refetch()} testId="guest-load-failed" />}</div></div>;

  const theme = inv.theme || {};
  // the look's own paper / ink / accent for everything below the invite
  const gvars = { "--g-ink": theme.details_ink, "--g-bg": theme.details_bg, "--g-accent": theme.accent, "--g-on-accent": theme.on_accent, "--g-card": theme.card };
  const down = () => body.current?.scrollIntoView({ behavior: window.matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth" });
  if (opened) {
    return (<>
      <div className="guest-open" style={{ "--invite-bg": inv.bg, "--g-deep": theme.deep, ...gvars }} data-testid={GUEST.page}>
        <div className="g-invite" data-testid={GUEST.invite}>
          <CoverHero wide={wide} scrolled={scrolled} onDown={down} startLeft={wide ? null : startLeft}><Card inv={inv} /></CoverHero>
          <div className="g-sheet" ref={body} data-testid={GUEST.details}>
            <Suspense fallback={null}>
              <GuestBody inv={inv} token={token} onSaved={saved} songCard={songCard}
                onConflict={() => qc.invalidateQueries({ queryKey: ["invite", id] })} />
            </Suspense>
          </div>
        </div>
      </div>
    </>);
  }
  const onOpened = (fromLeft = null) => { setStartLeft(fromLeft); setOpened(true); window.scrollTo(0, 0); };
  if (!inv.opening) return <><ClosedCard title={inv.title} theme={inv.theme} onOpened={onOpened} onTap={songFromTap} ready={ready} /></>;
  if (!first) return null;  // the loading screen covers everything until the closed picture is whole
  const Opening = { cake: CakeOpening, door: DoorOpening, pair: PairOpening }[kindOf(inv.opening)];
  return (<>
    <div className={`guest-bg guest-door ${ytSong ? "has-song" : ""} ${ready ? "" : "is-waiting"}`} style={{ "--invite-bg": inv.bg, "--g-deep": theme.deep }} data-testid={GUEST.page}>
      <div className="phone">
        <Suspense fallback={null}><Opening opening={inv.opening} onOpened={onOpened} onTap={songFromTap} title={inv.title} ready={ready}><Card inv={inv} /></Opening></Suspense>
        {inv.opening.sound_url && <SoundToggle />}
        {!ready && <p className="open-wait mono-label" data-testid="guest-opening-wait">one moment…</p>}
      </div>
    </div>
  </>);
}
