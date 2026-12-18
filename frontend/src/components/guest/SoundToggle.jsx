import { useState } from "react";
import { Volume2, VolumeX } from "lucide-react";
import { isMuted, setMuted } from "@/lib/doorSound";
import { muteSong } from "@/lib/songPlayer";

// small speaker in the corner during the opening; the choice stays on this phone
export const SoundToggle = () => {
  const [muted, set] = useState(isMuted);
  const flip = (e) => { e.stopPropagation(); setMuted(!muted); muteSong(!muted); set(!muted); };
  return (
    <button type="button" className="sound-toggle" onClick={flip} aria-pressed={muted}
      aria-label={muted ? "turn the opening sound on" : "mute the opening sound"} data-testid="guest-opening-sound-toggle" data-muted={muted ? "1" : "0"}>
      {muted ? <VolumeX size={18} /> : <Volume2 size={18} />}
    </button>
  );
};
