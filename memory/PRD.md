# knock knock — PRD

## Original problem statement
Invite maker for house parties, outdoor parties, Indian weddings and US weddings (full v3 brief from the user: 32 templates of generated artwork, maker flow, editor, song embed, share link, guest openings, RSVP by occasion, host view with CSV, a private passcode studio for approving artwork). Build order: 1) 9 house party images + studio, then STOP for approval; 2) house party maker + guest invite; 3) other occasions + openings; 4) my own inspiration + word search.

## User choices
- Image models: Gemini Nano Banana + OpenAI. OpenAI image (gpt-image-1.5) is not served by the Universal Key proxy, so Gemini is used: "detailed" = gemini-3-pro-image-preview, "fast" = gemini-3.1-flash-image-preview.
- Studio: passcode in env (STUDIO_PASSCODE), checked on server; 5 wrong tries -> 10 min lockout per visitor (+ site-wide lock after 20 fails so spoofed headers can't bypass it). Not linked anywhere.
- Missing art -> plain "artwork pending" panel. No text in images. Guests never log in. Brand name in one place (frontend/src/config/brand.js). Link sharing only. No extra features without asking. Emergent credit link exactly as given.

## Architecture
- FastAPI + MongoDB (templates, studio_sessions, studio_attempts). Art stored in Emergent Object Storage (knock-knock/art/{id}/{version}.jpg), served at /api/art/{id}?v= with disk cache, cropped to 1080x1920 JPEG.
- React: /studio (passcode gate, grid, per-card prompt edit, regenerate, drag/resize text areas, font variant preview, approved toggle, save). "/" is a holding page.

## Implemented (2026-12-15)
- Stage 2 (house party): home occasion picker (3 coming soon), presets grid (approved only), editor with live preview + 3 type pairings + write-it-for-me (Claude Sonnet 4.5 JSON, 15 calls/10 min per visitor) + bring list + Spotify/Apple embed check, invite create (7-char id, hashed manage token), share page /api/s/{id} with OG meta + 1200x630 preview, tall 1080x1920 download with "made with emergent", guest view with door swing opening, address hidden server-side unless RSVP "in", claims unique per item (partial unique index), notes as signatures, host manage page with counts/guests/claims/CSV.
- Rule from user: never toggle "approved" in the studio myself.
- 2026-12-15: RSVP limits (one answer per guest token; 5 new RSVPs per connection per invite per hour), claims only for "I'm in" (released on maybe/can't), 409 refreshes item list, song-specific create hint. mini preview + full-size dialog; 400px lazy thumbnails (/api/art/{id}/thumb) for looks grid and home; accessible names on pairing buttons; scrapbook regenerated with no faces, left UNAPPROVED for user.
- Openings: kind="opening" records in templates collection (studio "Openings" group, tap zone instead of text area). open-house-door generated + approved; public GET /api/openings?occasion=.
- All 9 house party templates approved (desi pop regenerated twice for real foil texture; scrapbook/mint text areas tuned).
- Stage 1 done: 9 house party artworks generated and reviewed (4 regenerated for edge-to-edge/outline quality); studio fully working; public GET /api/templates?occasion= returns approved only.

## Backlog
- P0 (after approval): Stage 2 — occasion picker, presets grid, editor, Write-it-for-me (LLM), song embed, share link/WhatsApp/9:16 download/OG image, door opening art, house party RSVP (address hidden server-side until "I'm in"), notes, host manage link + CSV.
- P1: Stage 3 — outdoor, Indian wedding, US wedding templates + openings and RSVP variants.
- P2: Stage 4 — my own inspiration (uploads, palette, 3 collage layouts), word-search template.
- 2026-12-15: "My own inspiration" (house party): up to 3 Pinterest pins (pin.it / full links; oEmbed then og:image; Pinterest domains only; cached by pin in pin_cache + /tmp, files expire 24h) or uploads. Vision brief (keep / decorations / drop / medium / composition / mood + palette with accents). Host toggles chips, then "make my look" = 2 options via Gemini 3 Pro Image with refs as style guides, Claude QA check (regenerate once, keep best attempt, note if still off), per-art text area/colour/fonts. NO preset recolour. Caps: 2 rounds/inspiration, 3 generating inspirations/visitor/day. Refs kept per session in /tmp/knock_inspo_refs and deleted when the invite is made. Code: backend/inspo.py, backend/pins.py, frontend components/inspo/*.
- Review image for the user: frontend/public/review/inspo-*.jpg (contains pin images; delete before publishing).
- 2026-12-15: Style step after picking a look (party name live on art, 6 ranked font pairings, 3 palette-derived text colours >= 4.5:1 (strongest preselected), top/middle/bottom positions with busy ones hidden; presets default to saved area; plate hugging text when no colour reads). Code: backend/textstyle.py (GET /api/looks/{id}/style, cached in template.style_meta), invite.style stored and applied server-side. "play our song" control (Spotify iFrame API on tap / Apple embed) + open-in link, song title via oEmbed/og:title. QR code (qrcode lib) on tall image bottom corner, palette-coloured, host switch (?qr=0/1). Not in live invite.
- 2026-12-16: Retired Sticker party, Desi pop, Carpet and velvet (RETIRED_LOOKS in server.py: kept+hidden if an invite uses it, else template record + cached images removed at startup; removed from seed). House party = 6 looks (Scrapbook note still awaiting user approval). Pick-a-look grid: 2 cols phone, 3 cols ≥1024px, page 1100px, thumbs; occasion pills wrap.
- 2026-12-16: Inspiration sources: Pinterest sign-in pins show a calm note + Download-image help + upload instead, link field cleared (code "signin"). Paste images anywhere / drag-and-drop onto the screen (overlay), file input accept image/* (phone photo library). All count toward 3. New hint text.
- 2026-12-16: Paste/drop tip hidden under 1024px. Full house-party test (iteration_7): all passed except HIGH: live invite/editor preview clips 'as designed' plate text when title wraps (render_tall fits fine). Minor: QR goes top corner when text at bottom; inspo Drop list can contradict palette; Drop not chips; disabled 'next' w/o hint; host tile label wraps. User asked to fix nothing until they reply.
