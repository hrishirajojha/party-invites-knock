import { BRAND_NAME } from "@/config/brand";

export default function HoldingPage() {
  return (
    <main className="gate fade-in" data-testid="holding-page">
      <p className="wordmark">{BRAND_NAME}</p>
      <h1 className="headline">invites are <em>getting dressed</em></h1>
      <p className="studio-sub">The invite maker opens soon.</p>
    </main>
  );
}
