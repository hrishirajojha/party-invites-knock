// Small marks for the three services, drawn in the current text colour.
const PATHS = {
  youtube: <><rect x="2" y="5" width="20" height="14" rx="4" fill="currentColor" /><path d="M10 9l5 3-5 3z" fill="var(--paper, #fff)" /></>,
  spotify: <><circle cx="12" cy="12" r="10" fill="currentColor" /><path d="M7 9.5c3.5-1 7-.7 10 1M7.5 12.6c3-.8 5.8-.5 8.3.8M8 15.5c2.4-.6 4.6-.4 6.5.6" stroke="var(--paper, #fff)" strokeWidth="1.6" strokeLinecap="round" fill="none" /></>,
  apple: <><rect x="2" y="2" width="20" height="20" rx="6" fill="currentColor" /><path d="M10 16.5V8l6-1.5v8" stroke="var(--paper, #fff)" strokeWidth="1.6" fill="none" strokeLinecap="round" /><circle cx="8.6" cy="16.5" r="1.6" fill="var(--paper, #fff)" /><circle cx="14.6" cy="14.6" r="1.6" fill="var(--paper, #fff)" /></>,
};
export const SERVICE_NAME = { youtube: "YouTube", spotify: "Spotify", apple: "Apple Music" };
export const ServiceIcon = ({ provider, size = 16 }) => (
  <svg width={size} height={size} viewBox="0 0 24 24" role="img" aria-label={SERVICE_NAME[provider]} data-testid={`service-icon-${provider}`}>{PATHS[provider]}</svg>
);
