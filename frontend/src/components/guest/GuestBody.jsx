import { InviteDetails, Notes } from "@/components/guest/InviteDetails";
import { GuestSong, OpenButton, SongHint, isPlayable } from "@/components/guest/PlaySong";
import { RsvpBlock } from "@/components/guest/RsvpBlock";
import { EmergentFooter } from "@/components/guest/EmergentCredit";
import { monogram } from "@/lib/wedding";

// the opened invite's sheet: details, the record card, the RSVP and the wishes
export default function GuestBody({ inv, token, onSaved, onConflict, songCard }) {
  const yt = isPlayable(inv.song);
  const wedding = ["indian_wedding", "us_wedding"].includes(inv.occasion);
  // the vinyl's label: the couple's initials, or the party's first letters
  const label = (wedding && monogram(inv.title).replace(/ · /, "&")) || (inv.title || "").split(/\s+/).slice(0, 2).map((w) => [...w][0] || "").join("").toUpperCase();
  return (<>
    <div className="g-body">
      {yt && <SongHint wedding={wedding} target={songCard} />}
      <InviteDetails inv={inv} />
      {yt ? <GuestSong song={inv.song} label={label} cardRef={songCard} /> : inv.song && <OpenButton song={inv.song} />}
      <RsvpBlock key={token || "new"} inv={inv} token={token} onSaved={onSaved} onConflict={onConflict} />
      <Notes notes={inv.notes} title={inv.occasion === "birthday" ? "birthday wishes" : undefined} />
    </div>
    <EmergentFooter />
  </>);
}
