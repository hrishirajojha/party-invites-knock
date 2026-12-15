import { EMERGENT_URL } from "@/config/brand";
import { GUEST } from "@/constants/testIds";

export const EmergentFooter = () => (
  <footer className="g-footer">
    <a href={EMERGENT_URL} target="_blank" rel="noopener noreferrer" data-testid={GUEST.footer}>made with emergent</a>
  </footer>
);

export const EmergentLine = () => (
  <p className="g-credit" data-testid={GUEST.credit}>
    <a href={EMERGENT_URL} target="_blank" rel="noopener noreferrer">this invite maker was vibe-coded with emergent. make yours</a>
  </p>
);
