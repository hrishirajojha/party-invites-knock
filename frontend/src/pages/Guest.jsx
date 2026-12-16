import { useState } from "react";
import { useParams } from "react-router-dom";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { api, errorText } from "@/lib/api";
import { HIDDEN_WHERE } from "@/config/occasions";
import { GUEST } from "@/constants/testIds";
import { ArtFrame } from "@/components/invite/ArtFrame";
import { InviteText } from "@/components/invite/InviteText";
import { DoorOpening, PlainOpening } from "@/components/guest/DoorOpening";
import { InviteDetails, Notes } from "@/components/guest/InviteDetails";
import { PlaySong } from "@/components/guest/PlaySong";
import { RsvpBlock } from "@/components/guest/RsvpBlock";
import { EmergentFooter } from "@/components/guest/EmergentCredit";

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
  const { data: inv, isLoading, isError, error } = useQuery({
    queryKey: ["invite", id, token],
    queryFn: async () => (await api.get(`/invites/${id}`, { headers: token ? { "X-Guest-Token": token } : {} })).data,
  });

  const saved = ({ guest_token, ...payload }) => {
    localStorage.setItem(tokenKey(id), guest_token);
    qc.setQueryData(["invite", id, guest_token], payload);
    setToken(guest_token);
  };

  if (isLoading) return <div className="guest-bg"><div className="phone"><p className="mono-label g-pad">opening…</p></div></div>;
  if (isError) return <div className="guest-bg"><div className="phone"><p className="form-error g-pad">{errorText(error)}</p></div></div>;

  const Opening = inv.opening ? DoorOpening : PlainOpening;
  return (
    <div className="guest-bg" style={{ "--invite-bg": inv.bg }} data-testid={GUEST.page}>
      <div className="phone">
        {!opened ? (
          <Opening opening={inv.opening} onOpened={() => setOpened(true)}><Card inv={inv} /></Opening>
        ) : (
          <div className="g-invite fade-in" data-testid={GUEST.invite}>
            <Card inv={inv} />
            <div className="g-body">
              <InviteDetails inv={inv} />
              {inv.song && <PlaySong song={inv.song} bg={inv.bg} />}
              <RsvpBlock key={token || "new"} inv={inv} token={token} onSaved={saved}
                onConflict={() => qc.invalidateQueries({ queryKey: ["invite", id] })} />
              <Notes notes={inv.notes} />
            </div>
            <EmergentFooter />
          </div>
        )}
      </div>
    </div>
  );
}
