import { useRef, useState } from "react";
import * as Dialog from "@radix-ui/react-dialog";
import { X } from "lucide-react";
import { CardBrushArt, DoorsArt, OpenDoorArt, PinNoteArt } from "@/components/maker/HowToArt";

const STEPS = [
  ["Pick an occasion", "house party, birthday, Christmas, a wedding and more.", DoorsArt],
  ["Choose a look", "or upload up to 3 pictures you love and we'll paint one inspired by them.", CardBrushArt],
  ["Add the details", "names, date, place on Google Maps, and a song from YouTube, Spotify or Apple Music.", PinNoteArt],
  ["Share the link", "Guests open it, hear the knock, and reply. Sign in to see every reply in one place.", OpenDoorArt],
];

const Step = ({ n, title, text, Art }) => (
  <li className="howto-step" data-testid={`howto-step-${n}`}>
    <span className="howto-art"><Art /></span>
    <div className="howto-words">
      <span className="howto-num">{n}</span>
      <p className="howto-title">{title}</p>
      <p className="howto-text">{text}</p>
    </div>
  </li>
);

export const HowToUse = () => {
  const [open, setOpen] = useState(false);
  const toOccasions = useRef(false);
  const start = () => { toOccasions.current = true; setOpen(false); };
  const afterClose = (e) => {
    if (!toOccasions.current) return;
    e.preventDefault();
    toOccasions.current = false;
    const reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    document.querySelector(".oc-grid")?.scrollIntoView({ behavior: reduce ? "auto" : "smooth", block: "start" });
  };
  return (
    <Dialog.Root open={open} onOpenChange={setOpen}>
      <Dialog.Trigger className="host-menu-link" data-testid="how-to-use-link">how to use</Dialog.Trigger>
      <Dialog.Portal>
        {/* the overlay is the frame: the sheet sits inside it with 24px around, never transformed off screen */}
        <Dialog.Overlay className="howto-overlay">
          <Dialog.Content className="howto-sheet" onCloseAutoFocus={afterClose} aria-describedby={undefined} data-testid="how-to-use-sheet">
            <div className="howto-head">
              <Dialog.Title className="howto-heading">How to use</Dialog.Title>
              <Dialog.Close className="howto-close" aria-label="close" data-testid="how-to-use-close"><X size={20} /></Dialog.Close>
            </div>
            <ol className="howto-steps" data-testid="how-to-use-steps">
              {STEPS.map(([t, x, Art], i) => <Step key={t} n={i + 1} title={t} text={x} Art={Art} />)}
            </ol>
            <div className="howto-foot">
              <button type="button" className="howto-start" onClick={start} data-testid="how-to-use-start">start making</button>
            </div>
          </Dialog.Content>
        </Dialog.Overlay>
      </Dialog.Portal>
    </Dialog.Root>
  );
};
