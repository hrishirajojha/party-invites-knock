import { MakerTop } from "@/components/maker/MakerTop";
import { EMERGENT_URL } from "@/config/brand";
import { HOSTAUTH } from "@/constants/testIds";

export const HostCredit = () => (
  <footer className="host-credit">
    <a href={EMERGENT_URL} target="_blank" rel="noopener noreferrer" data-testid={HOSTAUTH.credit}>this invite maker was vibe-coded with emergent. make yours</a>
  </footer>
);

export const HostShell = ({ children, testId }) => (
  <main className="maker fade-in" data-testid={testId}>
    <MakerTop />
    {children}
    <HostCredit />
  </main>
);

export const Refused = ({ error }) => (
  <HostShell testId={HOSTAUTH.refused}>
    <h1 className="headline">Not <em>your invite</em></h1>
    <p className="form-error" data-testid={HOSTAUTH.refusedText}>{error?.response?.status === 404 ? "This invite isn't on your account." : "Couldn't open this invite. Try again."}</p>
  </HostShell>
);
