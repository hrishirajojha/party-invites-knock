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
import { ClosedCard, DoorOpening } from "@/components/guest/DoorOpening";
import { CakeOpening } from "@/components/guest/CakeOpening";
import { PairOpening } from "@/components/guest/PairOpening";
import { SoundToggle } from "@/components/guest/SoundToggle";
import { InviteDetails, Notes } from "@/components/guest/InviteDetails";
import { GuestSong, OpenButton, SongHint, isPlayable } from "@/components/guest/PlaySong";
import { monogram } from "@/lib/wedding";
import { RsvpBlock } from "@/components/guest/RsvpBlock";
import { prepareSong, releaseSong, songFromTap, useSongReady } from "@/lib/songPlayer";
import { useDecoded } from "@/lib/decode";
import { artUrl } from "@/lib/api";
import { EmergentFooter } from "@/components/guest/EmergentCredit";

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
  const { data: inv, isLoading, isError, error, refetch } = useQuery({
    queryKey: ["invite", id, token],
    queryFn: async () => (await api.get(`/invites/${id}`, { headers: token ? { "X-Guest-Token": token } : {} })).data,
  });
  // a YouTube song is loaded and cued as soon as the invite arrives, so the opening tap can start it
  const ytSong = inv?.song?.provider === "youtube" && inv.song.video_id ? inv.song : null;
  useEffect(() => { if (ytSong) prepareSong(ytSong); }, [ytSong?.video_id]); // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => releaseSong, []);
  // the opening's pictures and the invite itself, fetched and decoded before the guest may tap, so the open never shows a blank frame
  const pictures = inv ? [inv.template?.image_url, ...Object.entries(inv.opening || {}).filter(([k, v]) => k.endsWith("_url") && k !== "sound_url" && typeof v === "string").map(([, v]) => v)].filter(Boolean).map(artUrl) : [];
  const pics = useDecoded(pictures);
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
  const yt = isPlayable(inv.song);
  // the look's own paper / ink / accent for everything below the invite
  const gvars = { "--g-ink": theme.details_ink, "--g-bg": theme.details_bg, "--g-accent": theme.accent, "--g-on-accent": theme.on_accent, "--g-card": theme.card };
  const wedding = ["indian_wedding", "us_wedding"].includes(inv.occasion);
  // the vinyl's label: the couple's initials, or the party's first letters
  const label = (wedding && monogram(inv.title).replace(/ · /, "&")) || (inv.title || "").split(/\s+/).slice(0, 2).map((w) => [...w][0] || "").join("").toUpperCase();
  const down = () => body.current?.scrollIntoView({ behavior: window.matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth" });
  if (opened) {
    return (<>
      <div className="guest-open" style={{ "--invite-bg": inv.bg, "--g-deep": theme.deep, ...gvars }} data-testid={GUEST.page}>
        <div className="g-invite" data-testid={GUEST.invite}>
          <CoverHero wide={wide} scrolled={scrolled} onDown={down} startLeft={wide ? null : startLeft}><Card inv={inv} /></CoverHero>
          <div className="g-sheet" ref={body} data-testid={GUEST.details}>
            <div className="g-body">
              {yt && <SongHint wedding={wedding} target={songCard} />}
              <InviteDetails inv={inv} />
              {yt ? <GuestSong song={inv.song} label={label} cardRef={songCard} /> : inv.song && <OpenButton song={inv.song} />}
              <RsvpBlock key={token || "new"} inv={inv} token={token} onSaved={saved}
                onConflict={() => qc.invalidateQueries({ queryKey: ["invite", id] })} />
              <Notes notes={inv.notes} title={inv.occasion === "birthday" ? "birthday wishes" : undefined} />
            </div>
            <EmergentFooter />
          </div>
        </div>
      </div>
    </>);
  }
  const onOpened = (fromLeft = null) => { setStartLeft(fromLeft); setOpened(true); window.scrollTo(0, 0); };
  if (!inv.opening) return <><ClosedCard title={inv.title} theme={inv.theme} onOpened={onOpened} onTap={songFromTap} ready={ready} /></>;
  const Opening = inv.opening.cake ? CakeOpening : inv.opening.corners ? DoorOpening : PairOpening;
  return (<>
    <div className={`guest-bg guest-door ${ytSong ? "has-song" : ""} ${ready ? "" : "is-waiting"}`} style={{ "--invite-bg": inv.bg, "--g-deep": theme.deep }} data-testid={GUEST.page}>
      <div className="phone">
        <Opening opening={inv.opening} onOpened={onOpened} onTap={songFromTap} title={inv.title} ready={ready}><Card inv={inv} /></Opening>
        {inv.opening.sound_url && <SoundToggle />}
        {!ready && <p className="open-wait mono-label" data-testid="guest-opening-wait">one moment…</p>}
      </div>
    </div>
  </>);
}
