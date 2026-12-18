import { useRef, useState } from "react";
import * as Dialog from "@radix-ui/react-dialog";
import { X } from "lucide-react";

const STEPS = [
  ["Pick an occasion", "house party, birthday, Christmas, a wedding and more."],
  ["Choose a look", "or upload up to 3 pictures you love and we'll paint one inspired by them."],
  ["Add the details", "names, date, place on Google Maps, and a song from YouTube, Spotify or Apple Music."],
  ["Share the link", "Guests open it, hear the knock, and reply. Sign in to see every reply in one place."],
];

const Step = ({ n, title, text }) => (
  <li className="howto-step" data-testid={`howto-step-${n}`}>
    <img className="howto-pic" src={`/how-to/step-${n}.jpg`} alt="" loading="lazy" />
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
        <Dialog.Overlay className="howto-overlay" />
        <Dialog.Content className="howto-sheet" onCloseAutoFocus={afterClose} aria-describedby={undefined} data-testid="how-to-use-sheet">
          <div className="howto-head">
            <Dialog.Title className="howto-heading">How to use</Dialog.Title>
            <Dialog.Close className="howto-close" aria-label="close" data-testid="how-to-use-close"><X size={20} /></Dialog.Close>
          </div>
          <ol className="howto-steps">
            {STEPS.map(([t, x], i) => <Step key={t} n={i + 1} title={t} text={x} />)}
          </ol>
          <button type="button" className="pill pill-ink pill-big howto-start" onClick={start} data-testid="how-to-use-start">start making</button>
        </Dialog.Content>
      </Dialog.Portal>
    </Dialog.Root>
  );
};
