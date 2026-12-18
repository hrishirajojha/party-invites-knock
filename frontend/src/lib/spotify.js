// Spotify's official iFrame API, loaded once.
let ready;
export const loadSpotify = () => {
  ready ??= new Promise((resolve) => {
    if (window.SpotifyIframeApi) { resolve(window.SpotifyIframeApi); return; }
    const prev = window.onSpotifyIframeApiReady;
    window.onSpotifyIframeApiReady = (API) => { prev?.(API); window.SpotifyIframeApi = API; resolve(API); };
    const s = document.createElement("script");
    s.src = "https://open.spotify.com/embed/iframe-api/v1";
    s.async = true;
    document.body.appendChild(s);
  });
  return ready;
};
