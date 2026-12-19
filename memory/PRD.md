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
- 2026-12-16: Text fitting shared: backend render.layout_area (shrink x0.92 steps to readable minimums 5.8%/3.7%/3.1% of invite width, then the area grows; letters-break only for over-long words; title line-height 1.14/1.25 script/1.4 Hindi). Live invite uses server layout from guest payload; editor preview fits locally (lib/fit.js mirror) and swaps to POST /api/layout after 250ms. No overflow:hidden on text. Limits: name 40, line 90 with counters. Paper panel: textstyle.with_panel (strict 3/97% contrast + busy>10) => panel_needed default on; switch in StyleControls (locked when no colour reads on art). Panel = palette lightest tint mixed 70% to paper. Test script backend/tests/fit_check.py.
- 2026-12-16: Inspiration options now have distinct art directions (inspo.DIRECTIONS): round 1 = Painted scene + Decorated frame, round 2 = Close-up + Paper cut; each led by a different palette colour (dominant_colours); vision compare_options remakes the 2nd if too alike; names from vision QA ("Lantern night frame"), deduped per session. Generated looks use BOLD text: name ~72-75% width bold (render._bold_blocks, BOLD_LINES fewest lines first, area widened to 84% and may grow to 42% H), line = 0.5x name, details >=0.04W bold; only thick fonts (textstyle.BOLD_PAIRINGS); colours need 7:1 (palette shades or cream, ink only as fallback), else soft palette panel. default_text() makes the tile match the editor default. colour_choices dedupe now only among passing colours (presets may now offer a 3rd colour).
- 2026-12-16: House-party opening replaced. Old green door (open-house-door) retired/deleted. 3 unapproved photo candidates open-house-door-modern-1..3 (photo: True -> no paper/print rules). After generation measure_door (vision + refine_door snapping) stores text_areas = [door leaf box, bell box]; adjustable in studio ("adjust door and bell"). DoorOpening: photo as still wall, door leaf = cropped photo layer rotating rotateY(78deg) on left hinge with edge thickness, shade, moving shadow, warm doorway light, invite scales forward from doorway; onOpened at 1.56s; reduced motion = fade. Guest invite has no door until user approves one (falls back to plain open button). NOTE: passcode in test_credentials.md was rejected by /api/studio/login (2 failed tries used).
- 2026-12-16: Pinterest blocks anonymous pin reads (oEmbed 403, page 200 empty shell, no og:image). Inspiration screen reordered: big "add up to 3 images" drop area first (click/paste/drop), Pinterest download help line, then smaller "or try a pinterest link" (hint "works for some pins"); link failures show calm note under the field, no upload-instead button. Fetch code unchanged. Tested iteration_8 (all pass).
- 2026-12-16: Door direction changed to walnut sunburst (user reference photo used as style ref at first build only via generate_art(refs)). White candidates retired/deleted. 3 unapproved candidates open-house-door-walnut-1..3; refine_door now finds the leaf seam inside a same-colour frame and the bell by local contrast near the vision guess. Opening adds a brass glint (overlay blend) that peaks then darkens. Waiting for user to pick a door before sending opening stills.
- 2026-12-16: Text sliders replace position buttons (PlaceSlider, useTextMove, /api/looks/{id}/spot, client boxFor mirrors spot_box, valign anchors, QR bottom corner clear of drawn text else top corner, og shows styled art). Mint object_bounds. iteration_9/10.
- 2026-12-16: "when" = WhenPicker (DateStrip 183 days + quick pills + in-page MonthGrid; TimeRuler 8:00-23:45, 15-min snaps). Ruler keyboard fix (single ease, latest target).
- NEXT (approved, in progress): Google Maps on "where". Plan: backend secret GOOGLE_MAPS_API_KEY; backend proxies Places autocomplete/details + reverse geocode with daily cap; Maps JS key served lazily to host only for the in-page map (pin drag); invite stores place {lat,lng,place_id,address,area}; guest gets area only before "I'm in" (server-enforced); after: address + static-free thumbnail + https://www.google.com/maps/search/?api=1&query=lat,lng&query_place_id=... link. User must restrict the key by HTTP referrer in Google Cloud console.

## Dec 2026 updates
- Google Maps on "where": backend/maps.py (proxy for suggestions, place lookup and reverse geocoding; daily cap 1500; 503 maps_off fallback), components/maps/*. Exact address, pin and link are sent to guests only after "I'm in"; editable area is shown before that. The user's key is INVALID, so suggestions and pin-dragging are untested (iteration_11 tested fallback and privacy).
- Host sign-in (Emergent Clerk: Google + email code), hosts collection stores only name and email. /parties, /parties/:id (guest list + CSV), /parties/:id/out. Private link box removed; old /manage links still work and attach on sign-in. Reply email straight after the first new reply each 24h per party, with unsubscribe link (hosts.py). iteration_12 passed.
- Plus-ones limit: fields.plus_ones_max (None = 5, 0 = none). Pills on the details step and on the guest list page (PUT /api/manage/{id}/plus-ones). Enforced on the server; earlier replies keep their number and are flagged when over the limit. Self-tested with curl and at 390px on the guest page.
- Backlog: valid Maps key + full maps test; walnut door pick (user); deferred UI polish from iteration_12; update old pytest files to send a host token.
- Dec 17 small-fix batch: paper placeholders for every thumbnail (components/common/Img.jsx), "add a party name to continue" hint, host page labels at 390px (counts grid 3 + heads row; party counts don't wrap mid-label), guest list grouped by answer (maybe listed apart; heads counts only "I'm in"), "leaving out" items in the brief are now toggle chips (bring_back on /inspo/{sid}/generate, added as a decoration and removed from "do not include"), editor preview always uses the server layout (no swap after typing). Pending after the door pick: studio owner bypass of the inspo caps, scene text placement before panel, forced-fail similarity test, "make 2 more" name check.
- Dec 17 inspiration follow-ups: studio passcode session (X-Studio-Token; studio token now in localStorage so it covers other tabs) lifts the daily and per-invite caps on analyze and generate. Owner rounds past 2 cycle the four directions, and names stay unique. Today's sessions are marked cap_reset (not counted). default_text tries every height (and narrower 72/62 boxes, stored as text_w) with the editor's own spot check before falling back to a panel. Forced similarity failure tested once (the second option was remade and differs in layout), and the hook was removed. "make 2 more" names: no repeats across 3 rounds.
- Dec 17 home + account: occasion cards in an even 2x2 grid (home uses maker-looks width 1100; the laptop fits 1280x800 with no scroll). The header's right group holds back + HostMenu: signed out = "sign in" pill (/sign-in?next=/parties, hidden on the sign-in pages); signed in = "my parties" + an initial that opens a dropdown with "sign out". Guest pages sit outside Clerk, so no button there. The home thumbnail only shows once an opening is approved.
- Dec 17 text placement rework: presets open at their saved spot, in their own colour, with no panel (resolve_style/applyStyle, saved plate = None; own_first puts the look's colour first). Moved text is one block placed by `move` {fx, fy, bounds} in render.layout_area/_place_block and fit.js placeBlock: edges go from margin to margin, and alignment by thirds never shifts the block. The panel hugs the block with equal MOVE_PAD padding and is drawn as paper (`_paper` + .inv-paper). Preset slider frame h is now 30 (custom 45), so the busy/contrast reading matches the block. Line and date are 0.52 of the name size everywhere. The sliders have tick marks at the original spot, plus "back to original". Meta cache key v14. Old invites keep their stored style.
- Dec 17 guest page: the opened invite is full-height (CoverHero: visualViewport height; on narrow screens the art covers with the sides cropped, shifted so the text stays 12px inside). There's a "details and rsvp" pill. The details sheet colours come from guest_theme(palette) {details_bg, details_ink (7:1), deep}, and laptops get a deep page colour. Walnut door candidate 1 APPROVED by the user (open-house-door-walnut-1); the door fills the screen (phones dvh, laptops a 100vh column). The fallback without an opening is ClosedCard (palette colour, party name, "tap to open", fade). The door-to-hero handover slides into place; .rsvp-done keeps dark ink on lime.
- Inspiration (Dec 17): DIRECTIONS follow the brief medium (A full composition, B border + big plain panel), lettering filtered from the brief and failing QA, panel required for B or a panel brief (panel_area), 3 attempts per option, failed tiles hidden with "try again" (/inspo/{sid}/retry, no round cost), and interrupted looks resumed on startup. An all-failed round gives its round back.
- Dec 17 house party fonts: six pairings only (textstyle HOUSE_PAIRINGS, ordered per mood by HOUSE_ORDER; custom looks store font_mood). Gothic = Old London + Marcellus, Pixel = hosted pixel.ttf (name table renamed to Pixel) + DM Mono 500, Tall poster = Bebas Neue + Instrument Serif italic, Retro script = Yesteryear + Josefin Sans 600, Chunky = Titan One + DM Sans 600, Street = Sedgwick Ave Display + Archivo Narrow 600. The hosted faces are in frontend/public/fonts (@font-face in index.html) and backend/fonts. Script and gothic headings are never caps. Hindi names fall back to Tiro/Mukta, with a note under the pairings. iteration_16 passed 54/54. Licence caution: Old London's fsType is restricted; Casa Leru is personal use only (not used).
- Dec 17 door bell + sounds: openings have `bell {x,y,d}` (% of the image; centre, diameter as % of width). Mark it in the studio with "mark the bell" (click + size slider). Glow and tap target (>=44px) are drawn from that point. CC0 BigSoundBank sounds in frontend/public/sounds (doorbell #8 s2880 trimmed to 1.4s, door opening #1 s2428 trimmed to 1.08s) are preloaded with Web Audio. The door opens on the "dong" (380ms); vibrate(30). Fixed the studio list 500 (bell boxes under 4% are clamped at startup). iteration_17.
- Dec 17 inspiration takes: replaced scene/frame with Option A "true to the references" and B "the opposite take" (flip() on background, lead colour, scale, text area and medium). check_art records the five points (profile) plus counts/repeated. A take that shares more than 1 point with an earlier option is made again (REMAKES=2, keeps the best). Takes are made one at a time; round 2 uses plan_pair. Each take gets its own pick_items. A take that leans on one technique only sees the references made that way (brief.ref.per_ref). Names are max 3 words. Test session 576b22600c20440d8fd9658fdd415dc7: all 4 options share at most 1 point with each other.
- Review files for the user live in frontend/public/review (videos and stills). Remove them before publishing.
- Dec 17 text spaces: check_art returns `spaces` (kind, cx, cy, w, h, tilt). text_spaces() accepts 1 band + ≤1 panel (band ≥70×6%, details ≥55×12%; with no panel, the calm empty_area is used) or 1 panel (≥55×20%), and otherwise fails so the image is made again. space_text() picks a contrasting colour per space and adds paper only on a calm details area that needs it. Looks store spaces=true and title_band; text_areas carry tilt and plate. Layout: render.area_space/_space_blocks/_band_title and fit.js layoutSpace mirror each other; strict fit, no growth, always centred. The "saved" start position = the spaces; moving the sliders falls back to one block, and "back to original" restores the spaces. Prompt layouts: even options "band", odd options "panel" (LAYOUTS). iteration_18 passed (14 new pytest tests); old text-style tests need a Clerk JWT.
- Dec 17 inspiration limits: generating needs Clerk sign-in (401 code signin → "sign in to make your own look" + sign-in link). 5 invites/day per account (user_id on the session); 40/day per connection (ip_hash) as an abuse ceiling; app-wide daily_budget (db.app_settings id=inspo, default 200, edited in the studio BudgetControl). Owner = studio passcode session (12h): no limits + "owner mode: no limits" badge (GET /api/inspo/owner). Cap messages are ink-coloured with "see presets". A fully failed round doesn't count. Analysing references: 60/day per connection. Allowance reset 17 Dec via cap_reset. iteration_19 passed.
- Dec 17 exact place: PlaceIn has lat/lng (optional), place_id, name, address, link (Google-only share link). maps_link order: pasted link as is → place_id + coords (query=lat,lng&query_place_id) → pin coords → full typed text + area. New endpoints: /api/maps/share (parses/resolves a share link, no key) and /api/maps/open (the exact guest URL, used by the host's "test this link"). Picking a suggestion saves name, full address, coords and ID, with where = "Name, Neighbourhood". The guest payload gets address_line (full address or area). The editor has PlaceConfirm (name, address, thumbnail, test link), ShareLinkInput, and an ambiguity list on blur (needs the key). GOOGLE_MAPS_API_KEY is INVALID (API_KEY_INVALID, 32 chars), so the picked-place path is untested. iteration_20 passed (typed + link paths).
- Dec 17 pearl background: kind "background" templates bg-pearl-1..3 (occasion "maker", plain prompt, no IMAGE_RULES). Each makes a tall 1080×1920 and then a wide 1920×1080 (make_wide, using the tall image as reference). Approving one unapproves the others; it needs a wide version first. GET /api/background; GET /api/bg/{id}/{tall|wide}/{780,1080|1280,1920}.jpg (resized, q68, cached). PearlLayout (ClerkAuthProvider routes = all maker screens) adds body.pearl and the CSS vars: a fixed ::before layer with a 50% pearl wash, or a pale gradient fallback when none is approved. In pearl: --paper/--card #FBFAF8, --cobalt #3D48A8 (≥4.5 on the darkest washed pixel; 7.5 on cards); fields, pills and panels are solid card colour through :where(). The guest page and studio are unaffected. The user must pick and approve one in the studio "Backgrounds" section.
- Dec 17 guest contrast: every filled piece in .g-sheet resets --ink/--paper/--line for itself (lime pills, answer chips, rsvp-done). Fields: #FBFAF8 bg, ink text and caret, #67635B placeholder. Disabled pill: no fill, dashed g-ink outline, opacity 1. The footer pill and credit/signatures use the surface's --ink. Lock note is inline (.g-lock). Check: `python3 /app/tests/contrast/guest_contrast.py [ids]` (default dark 7aeI9V8, mid K5Sxpn9, light x702f2v; 5 states each at 390px; screenshots in public/review/contrast; deletes its "Contrast check" RSVPs). Before: 36 failures; after: 0 of 223.
- Dec 17 place line: maps.place_line(where, area) gives "place, area" (the area is skipped if the name already contains it) and street_line(place, line, area) gives the street parts before the area, city or postcode. Guest payload: where = place line after "in", address_line = street. lib/place.js placeLine mirrors this for the host pages (Party, PartyOut, Manage). The reply email shows the place line. The guest artwork uses the place line after "in"; the download image stays hidden. Pearl contrast fixes: .char-count/.place-stops #48443D, placeholders #67635B. The testing agent fixed --cobalt self-reference (iteration_21).
- Dec 17 house party fonts v2: six 3-font pairings (textstyle HOUSE_PAIRINGS name/display/accent(tagline)/detail/caps=False). Tagline sentence case (render.sentence / fit.js sentence); details in variant.detail, uppercase, TRACK 0.14em (per-letter draw on server, letterSpacing+textIndent in browser), PRE extra gap above, sizes 0.29k (regular) / min(max(0.031W,0.28 name),0.036W) (bold) / 0.56 line (spaces). New Google fonts: Marcellus SC, DM Mono italic 500, Fraunces italic 600, Covered By Your Grace, Space Mono 700; Playfair italic 600 (ITALIC_WEIGHT). Startup house_fonts() migrates house looks' variants + invites' styles with a house display font. iteration_22 passed. Review: public/review/fonts-*.jpg.
- Dec 17 style step one-drawing: meta.reading (135x240 gamma-encoded luminance map, colour candidates incl. cream/white/ink/palette tints, art palette, spaces). lib/reading.js reads 5/50/95% luminance under the real text block each frame; offer() light+dark (light first on dark art), panel only when none passes, panel colour = art palette colour nearest the background; snapFor() snaps into the artwork's own band (-> saved) or panel (space:N, no app panel). Style step draws locally (no server layout swap); sliders no longer ease on release. StyleIn gets snap + panel_colour; textstyle.resolve_move validates picks. Panels: torn clip-path edge (browser) / noise-mask paper (render._paper), no shadow. Check: python3 /app/tests/drag/drag.py (9/9 releases identical). Review: public/review/drag-disco-390.mp4, drag-still-*.jpg.

## Dec 17 2026 — Gold silk maker background (not published)
- Host's gold picture is bg-gold-1 (kind background, NOT approved — host approves in studio). Tall = cleaned 1.5x upscale; wide = AI side extension with original pasted unchanged in the middle (feathered join). Stored in object storage; seeded paths in templates_seed.py. Pearl candidates retired (hidden).
- Maker screens: fixed background, 0.3 ivory wash, ivory #FBF6EA cards/fields with ink outline, bronze accent #7A4A14 (CSS var --cobalt in body.pearl), text on picture is ink (5.8:1 at darkest pixel). Review params: ?bg=bg-gold-1 previews unapproved bg; ?sel=gold shows gold (#D9A93B) selected state vs lime — remove after host chooses.
- Contrast matrix (artwork text on guest/editor/download, 390+1280, 5 approved presets + dark/light/busy generated): all measured lines pass after fixes (saved own colour needs 8% margin; test used saved_ok). hp-scrapbook-note unapproved so not tested. Some guest reruns blocked by the 5-replies/hour limit.
- Queued next: replace house-party door with uploaded image + uploaded doorbell.mp3 (layers, 3D hinge swing, studio Openings upload with corners/bell/hinge).

## Dec 17 2026 — Gold selected state, small fixes, red door + host doorbell (not published)
- Maker selected state = deep gold #B8821C (body.pearl --lime); guest keeps lime. Disabled pills on maker screens: ivory, dashed ink, #5E584E. Ink pills fixed (a:not(.pill-ink)).
- Pearl backgrounds: image links removed from records (storage has no delete API); every URL 404s. bg-gold-1 approved (host's approval had not saved; applied per host).
- Owner mode (X-Studio-Token) skips the 5 replies/hour RSVP limit.
- Door: open-house-door-red-1 (host photo, as is). backend/openings.py cuts leaf (shoes painted out) + front (mat & shoes) layers; /api/door-layer/{id}/{leaf|front}.png. Corners/bell/hinge editable in studio OpeningCard + upload (/api/studio/openings, 9:16 only). Startup migration 'red-door' approves it once, unapproves walnut.
- Sound: host's doorbell mp3 via public CDN URL (frontend/src/lib/doorSound.js); door-open sound removed. Door starts at 140 ms (second note); total ~1.64 s.
- Review files: /app/frontend/public/review/door-390.mp4, door-1280.mp4, closed/half-open/fully-open-{390,1280}.jpg, pill-*.jpg.
- Backlog: delete/retire uploaded openings in studio; show upload button even with no openings; gap above keep-party pill; door hint overlaps doormat at 390.

## Dec 17 2026 — "My own inspiration" fix, no raw errors (not published)
- 404 cause: never reached the backend (no 404 in its logs); came from the preview gateway while the preview was waking (services restarted 17:19), and errorText printed axios's raw message.
- lib/api.js errorText: only our own plain 4xx messages, else "That didn't work. Try again."; components/FailNote.jsx (ink, try again) used in inspo, editor send, guest load, RSVP, song, maps link, manage, studio list; lib/failToast.js (toast + try again). .form-error now ink.
- Inspiration: analyze needs sign-in or owner (server returns code signin); signed out shows "sign in to make your own look", images kept. Drop area solid ivory dashed; hints on ivory card; full = "3 of 3 added / remove one to add another", stops taking more (paste/drop too).
- E2E test: /app/tests/e2e/test_inspiration_path.py (signed out x upload/paste/mix; signed in upload; owner mix). Review: /review/inspiration-path-390.mp4, inspiration-screen-1280.jpg.
- Known: the "true to your images" option is often turned away by the art quality check (details panel too small / repeated / missing), so hosts often get 1 option + "try again".

## Dec 17 2026 — Faster invite creation (not published)
- Options: fast painter gemini-3.1-flash-image-preview, both painted in parallel (asyncio.gather), each saved/shown when it passes; one combined vision check per image; RETRIES=1; reference profile computed in background after the brief. Template field `stage` (colours/painting/painting again/checking) drives plain-word progress; poll 1.5 s.
- Options are painted at the painter's standard size (768x1376, same as before); the small 512 size saved only ~1 s and would need a redraw that changes the picture and its checked text colours, so no separate full-size redraw.
- UI: paper shimmer placeholders (9:16), stage line, "while you wait" name + tagline (sessionStorage kk_early_fields) carried into editor for custom looks.
- "make my invite": invite saved, background prepare of tall image (QR on/off) + link preview; GET /api/invites/{id}/image-ready; download button shows "preparing your image" until ready.
- Timings: /app/tests/perf/before.json, after.json (measure.py). Inspiration first option 107 s -> 16 s; round 107 s -> 29 s; is-out 0.2-0.6 s.

## Dec 17 2026 — Song: host-chosen YouTube clip (not published)
- backend/songs.py: YouTube/YouTube Music links (watch, youtu.be, shorts, embed, live, music.youtube.com) -> {provider youtube, video_id}; oEmbed check refuses non-embeddable ("this video can't be played here..."). Spotify/Apple -> button only + note. Invite song stores start/end/autoplay (ClipIn: start, length 15/30/45/60, autoplay).
- Host: components/song/ClipPicker.jsx + ClipBar.jsx (YouTube player, draggable clip window, times, length pills, play my clip, autoplay switch). Editor sends song_clip.
- Guest: components/guest/PlaySong.jsx NowPlaying (YT iframe 200px+ with controls, start at clip start with fade in, stop at end with fade, play again, pause button, "tap to play our song", then "tap the play button on the video" for strict phones; pauses on tab hide). Spotify player card removed; only "open in Spotify/Apple Music".
- Emulated: Pixel 7 (Chrome default policy) autostarts at the chosen point after the door; iPhone 13 emulation (strict gesture rule) needs a tap on the YouTube player. Real-device check pending by user. Test invite: /i/SONGtst (starts 1:05).

## Dec 18 2026 — Prompt 1 (part 1): Seasonal party + birthday theme (not published)
- Occasion seasonal_party (wide card on Home); kinds via db.seasons {christmas 11-15..12-26, new_year 12-01..01-01}, GET /api/seasons (in season only), studio GET/PATCH /api/studio/seasons/{id} (Studio "Seasonal kinds" dates).
- Templates: fields theme ("birthday") and group ("christmas"/"new_year"). GET /api/templates?occasion&theme&group; birthday looks occasion house_party, theme birthday, shared with outdoor_party.
- 11 looks generated (ny-*, xm-*, bd-*), NOT approved; contact sheet /review/seasonal-birthday-looks.jpg. House pairings ordered by font_mood.
- Editor loads any look by id (/api/looks/{id}); inspiration sessions carry occasion.
- Fixed: studio generate-missing no longer queues failed custom looks.
- NEXT (after host approves looks): full flow test (1 Christmas, 1 NYE, 1 birthday at 390/1280 incl. contrast + sliders), then openings (gift box, champagne bottle; 3 candidates each; silent unless host sends sound files).

## Dec 18 2026 — Prompt 2 (part 1): Outdoor party (not published)
- outdoor_party live (occasions.js), LIVE_OCCASIONS in invites.py. 8 looks op-* generated, NOT approved; sheet /review/outdoor-looks.jpg; text areas fitted by eye.
- Outdoor pairings (textstyle OUTDOOR_PAIRINGS/OUTDOOR_ORDER via PAIRING_SETS): Garden serif (Cormorant 700 heavy title), Postcard (Playfair 800 heavy title), Sunny script, Picnic, Typewriter (Special Elite, font file added), Poster. HEAVY_TITLE in render.py & fonts.js.
- RSVP outdoor: ride need/offer (Rsvp.ride; host Rides summary + per guest; CSV column), "what to carry" (fields.carry, editor list for outdoor, guest row). Birthday looks in outdoor keep occasion outdoor_party on the invite (opening follows occasion); their fonts stay the house pairings.
- NEXT after approval: full flow test 2 outdoor looks 390/1280 with contrast; picnic blanket opening (3 candidates, mark folds + tap point, silent without host sound).

## 2026-12-18 Seasonal look fixes (awaiting user approval, not published)
- Studio regenerate now accepts `edit` (changes the current artwork using it as the base image); history keeps old versions.
- Midnight sparklers + Snowy window: edited to full bleed (no paper border/torn edge).
- New looks xm-pine-tag-1 / xm-pine-tag-2 ("Pine and big tag 1/2"): bigger kraft tag (~63%x45%, ~68%x56%); text area on the tag. Original Pine and paper kept.
- Seasonal RULES now forbid paper borders/torn edges/margins.
- Border audit: frames found on bd-balloon-bunch, hp-retro-editorial, op-dusk-garden, op-red-marker-note, op-retro-sunburst; hp-mint-champagne has a designed inner frame.
- NOTE: preview DB shows 0 seasonal/birthday looks approved (user said they approved nine) — clarify.
- Disco countdown details text is unreadable in studio preview (dark on dark) — needs a contrast fix.

## 2026-12-18 Approvals + outdoor full flow
- Root cause of lost approvals: studio "approved" switch only changed local state; it saved only with the save button. Now saves on tap (StudioCard, OpeningCard).
- Approvals survive new builds: backend/approved_looks.json is rewritten on every studio change/approved art; seed() inserts pinned artwork + approval on a fresh DB. Restarts never reset approvals (seed is $setOnInsert).
- Restored 7 outdoor approvals (all except op-dusk-garden). Dusk garden edited to full bleed, text space moved to sky (22,5,56,27), unapproved.
- Not approved in DB: hp-scrapbook-note; all 11 seasonal/birthday looks (user says 9 were approved — needs re-approval; which 9 unknown).
- iteration_26: outdoor full flow (Poolside ticket, Garden table, 390+1280) all pass, contrast all >= 9.9:1.
- Fixed: selected lime pills no longer show hover colour on touch (@media hover).
- NEXT (requested): Birthday as its own occasion — 6-card first screen (Birthday+Seasonal / House+Outdoor / Indian+US wedding), move 3 bd looks, remove birthday pill, 3 new looks (kids bold, dark glam evening, soft pastel), details (whose birthday, turning, gifts line), "birthday wishes" wall, cake candle opening from user's 2 images (tap/swipe, optional mic on tap only), user-supplied sounds only.

## 2026-12-18 Birthday occasion (not published)
- Birthday is its own occasion (occasion "birthday", house pairings). Home: 6 cards 2x2x2 (Birthday+Seasonal / House+Outdoor / Indian+US wedding). Birthday "coming soon" until a cake opening is approved (useLiveOccasions; backend NEEDS_OPENING check).
- bd-* looks migrated from theme to occasion; theme pill removed. New unapproved looks: bd-kids-pop, bd-evening-glam, bd-soft-pastel.
- Fields: title = whose birthday; turning (1-120), show_age switch -> heading "X turns N" (heading() in invites.py, birthdayHeading in BirthdayFields.jsx); gifts line. Guest: gifts row, "birthday wishes" wall, wish placeholder.
- Cake opening: studio "Birthday opening" section: upload lit + out photos (POST /api/studio/cakes), flames auto-found from difference (find_flames), editable dots, try, approve. Guest CakeOpening: flicker, tap/swipe, flames out L->R (~480ms), smoke, brighten to out photo, invite forward. Mic only after tapping "or blow into your phone" (useBlowDetector). No sound yet (user to supply).
- Test cake open-birthday-cake-48d5611b ("Test cake (for checks only)", generated by agent) is unapproved; retire/remove once the user's photos arrive. open-birthday-cake-bb2c1627 retired.
- iteration_27 all pass. Fixed after: glow flash on blow, QR label without song ("scan to open and RSVP"), cake hint wraps at 390.

## 2026-12-18 Seven openings from the user's photo pairs (not published)
- User zip (/tmp/op, not in app) stored as openings by /app/tests/seed_openings.py (approved, pinned): open-house-party-photo (door: corners+layers, open photo behind leaf, doorbell mp3 at 70%, door moves 0.2s after tap), open-outdoor-blanket (blanket, open_area), open-indian-doors (doors), open-us-envelope (envelope: open photo only, flap folded via CSS 3D, initials from title), open-christmas-gift (gift, group christmas), open-nye-bottle (cork, group new_year), open-birthday-cake (cake, 6 flames auto-found). Old red door + test cakes unapproved/retired.
- Opening docs: effect, text_areas=[moving part, tap point], line (hinge/fold), out_path (open photo), sound_path. One approved opening per occasion+group. Seasonal invites pick opening by template group.
- Frontend: PairOpening.jsx (blanket/doors/envelope/gift/cork), DoorOpening uses open photo + own sound, CakeOpening; reduced motion = fade. Studio Openings: PairCard (mark part/tap, line slider, replace closed/open/sound via FileSwap, try, approve), FileSwap also on door + cake cards. /try-opening/:occasion[?group=] page shows an approved opening full screen.
- Home thumbnails = closed photos (seasonal: in-season kind). US wedding line "break the wax seal to open". Birthday now live (cake approved).
- Recording: /app/frontend/public/review/all-seven-openings-390.mp4 (script /app/tests/record_openings.py). No mic requested in any opening.

## 2026-12-18 First-screen cards rebuilt
- One card layout (Home.jsx OccasionCard + .home .oc-* CSS): text left, 9:16 thumb right (66px phone / 84px >=768), card min-height = 1.5x thumb, equal rows, phone one per row. Thumb slot only after the image loads (no blank box).
- Seasonal thumb: Christmas until 26 Dec, then champagne until 1 Jan (useOpeningThumbs). US wedding card thumb = sealed reference photo (card_path/card_version on open-us-envelope).
- Screenshots: /review/home-cards-{390,1280,1440}.png

## 2026-12-18 Indian wedding opened (looks awaiting approval, not published)
- 7 looks iw-* (IW_RULES) generated, unapproved; Maroon durbar + Theatre stage edited to full bleed; sheet /review/indian-wedding-looks.jpg.
- Fonts: INDIAN_PAIRINGS (Royal/Classic/Flowing script/Regal serif/Folk/Modern) + INDIAN_ORDER; new files CinzelDecorative-Bold, YatraOne, Gloock, RozhaOne (Hindi partner for Gloock; Yatra One draws Hindi). index.html loads them.
- Details: WeddingFields.jsx (two names -> "A & B", events Haldi/Mehendi/Sangeet/Wedding/Reception each when/where/dress). Main when/where = Wedding event (or first). Backend PartyFields.events (WeddingEvent), title max 46; create requires >=1 event.
- RSVP: per-event switches (answer in if any), side bride/groom (required), plus-ones, "a note to the couple". Guest payload events with place shown per event only if guest attends it. Host: per-event & per-side counts (GuestList WeddingCounts), CSV side + events columns.
- indian_wedding live:true on first screen and LIVE_OCCASIONS.
- PENDING: user approves looks -> full flow test (2 looks, one Hindi name, 390+1280, contrast). Opening: user's photo pair (open-indian-doors) already approved; ask whether to still generate 3 candidates.

## 2026-12-18 US wedding opened (looks awaiting approval, not published)
- 7 looks us-* (US_RULES), unapproved; Golden sun, Stained glass, Night sky edited full bleed; Night sky area (27,34,50,38) set in DB (seed still 22,32,56,40). Sheet /review/us-wedding-looks.jpg.
- US_PAIRINGS/US_ORDER (Timeless, Editorial, Calligraphy, Modern serif, Romantic(Italiana), Coastal). Italiana font added.
- Details: two names (WeddingNames), when/where/dress as house, registry_url + hotel_url (https), meal choices (BringList kind meals); no bring list, no events.
- RSVP: attending / not attending only (maybe rejected), meal required if host set meals, plus-ones by host limit, song request, note to the couple. Host: MealCounts (answers + meals), per-guest meal/song; CSV meal + song request; counts.meals.
- us_wedding live:true. Opening: user's envelope (open-us-envelope) already approved; ask whether to still generate 3 candidates.

## 2026-12-18 Removals + wedding fixes
- Deleted look docs op-airmail-postcard, op-retro-sunburst, iw-sealed-envelope, iw-card-deck (no invites used them; local cache files removed; object-storage files not deletable from here) and removed from seed.
- Approved (user decision): iw-palace-scroll, iw-lotus-garden, iw-theatre-stage. Maroon durbar edited (generic haveli, area 16,20,68,34), Folk sunburst area (30,39,40,21), Golden sun = parchment (no dark sky), Night sky = indigo only (light text variants) — all unapproved, awaiting user.
- Indian wedding card: needsLooks 4 (coming soon until 4 approved). Openings: keep user's pairs (no generation).
- iteration_28: full Indian wedding flow passes (contrast 11.6-12.5:1) after fixes: empty registry/hotel links sent as null for all occasions, WeddingEvents functional updates, both names required.
- Open: RSVP side not required by API; WhereField duplicate ids in events; gap above host guest group title; Brunch plate sample text low contrast in grid.

## 2026-12-18 US wedding approvals + test
- Approved (user): us-oxblood-seal, us-stained-glass, us-coastal-navy, us-night-sky (restored to torn-paper version eadf11..), us-rococo-romance (area 22,32,56,36), us-lace-lilies (area 20,28,56,38). Golden sun redrawn ivory/gold + parchment, unapproved. US card needsLooks 4 (now live, 6 approved).
- iteration_29: US wedding full flow passes (contrast 11.7-12.5:1). Fixed after: seal initials per name with Unicode letters, US lock note "you're attending", registry/hotel links https only (front + back).
- Open: host count cards/groups/CSV use party wording for US (maybe 0), gap above group title under count cards, wedding sample copy/placeholders in maker, meals testids reuse carry ids, "" links 422 for API clients, Indian RSVP side not required server-side.

## 2026-12-18 Inspiration for weddings (user-reported failure)
- Root cause: POST /api/inspo/analyze occasion Literal lacked birthday/indian_wedding/us_wedding -> 422 -> generic "That didn't work". Fixed.
- People: brief prompt ignores people; PEOPLE regex filters keep/decorations/drop and medium/composition (no_people); brief.has_people -> note "Those pictures have people in them, so we kept the setting and left them out." Painter gets prompt only (refs go to vision only).
- Calm errors: InspirationPanel calm() -> "Something went wrong on our side. Your pictures are saved, try again in a minute."; backend 502 same text. Failed analyze creates no session (doesn't count); empty rounds refunded.
- Custom looks use the occasion's pairings (space_text/default_text occasion).
- iteration_31 found QA rejecting plural items as "repeated": is_many() lets plural/mass items repeat (prompt + check). save_look errors mark the look failed instead of crashing the round.
- After fixes (API, owner token): Indian refs -> 2/2 options, US refs -> 2/2 options, no people. Sheet /review/wedding-inspiration-options.jpg. UI re-run at 390/1280 after the fix not yet done.

## 2026-12-18 Wedding inspiration artwork quality
- Weddings (indian_wedding, us_wedding) use their own prompt + check in backend/inspo.py (wedding_prompt, check_wedding): one framed composition
  (option A frame/border, option B scene through the setting's architecture) around one open centre; never painted boxes/bars; style sentence
  (brief.medium) followed exactly; same setting as references (brief.setting); all kept pills used; checker compares with references and flags
  painted boxes, flat vector, scattered stickers, framing, off-subject, people, lettering; one redraw. Text goes in the open centre; paper panel only if contrast needs it.
- ask_json: garbled vision replies are asked again once instead of failing the attempt.
- Early fields while painting: two names + wedding tagline for weddings; pairing samples use occasion sample lines.
- US wedding host page, parties list and CSV say attending / not attending (no maybe).
- Browser tests (iter31_inspo_people.py) passed for Indian+US at 390 and 1280; sheet at /review/wedding-inspiration-v2.jpg.
- Tried and removed: failing looks that show "left-out" items (it conflicted with the setting and failed every US option).

## 2026-12-18 Wedding names + wording
- Weddings: "bride's name" then "groom's name" boxes (WeddingNames in WeddingFields.jsx) in while-you-wait, style step and details step; heading "Asha & Ravi"; both required.
- Wedding tagline example "together with their families"; no party wording in the wedding flow (occasion pills show only the two weddings; "my invites" nav; write-line is wedding-aware).
- Pills: fire becomes flowers (no_fire), clothing words filtered out like people. Failed looks show only "try again" (generate hidden).
- "4 looks didn't come out" root cause: session created 05:08 under old code; its attempts failed on the old band/panel check (05:09, 06:23) and during a 4-min window (06:35-06:39) with a too-strict "left-out items" check, since removed.
- Browser test /app/tests/e2e/iter32_wedding_names.py: Indian+US at 390/1280 all pass. Sheet /review/wedding-names-and-options.jpg.

## 2026-12-18 Monogram, families line, Hindi names
- Weddings: monogram of the couple's initials ("A · R", Hindi "आ · र") above the names; same rule in backend/invites.py (monogram/initial) and frontend/src/lib/wedding.js; drawn as a "mono" block in render.py and fit.js (all three layouts).
- Indian wedding: optional bride_family / groom_family fields (FamiliesField) -> "with the blessings of X & Y" under the tagline ("blessing" block); on preview, guest invite and download (tall5 cache key).
- Test /app/tests/e2e/iter33_monogram.py: Indian 390 (Hindi names), Indian 1280 (Hindi names + families), US 390 (Hindi), US 1280 (English) all pass. Sheet /review/wedding-monogram-hindi.jpg.

## 2026-12-18 Song starts from the opening tap
- GuestSong (components/guest/PlaySong.jsx) is mounted with the guest page (iframe allow="autoplay; encrypted-media", cued at the clip start), outside the open/closed views so it never reloads.
- Every opening (doorbell, bow, cork, cake, tassel, seal, blanket, plain card) calls onTap first in its tap handler -> tapPlay(): pins the card as a 200x200 mini player (data-mode mini) and calls playVideo in the same tap.
- Docks into the record card (SongSlot) when the clip ends or the slot scrolls into view; blocked start -> pulsing "tap to play"; clip window kept (seek to start, stop at end).
- Test /app/tests/e2e/iter34_song_autoplay.py (test invites SONGhp/xm/ny/bd/iw/us/od): Chrome 390 + 1280 all 7 start by themselves; iPhone emulation (Chromium, iPhone 13 profile, gesture-required policy) all 7 show "tap to play".
- Noted: no seasonal or birthday looks are approved in the db or approved_looks.json.

## 2026-12-18 App screens: two typefaces
- App screens use only Instrument Serif (display 40/56, heading 28/36, note italic 20, song title 20) and DM Mono (body 400 15/1.5, label 500 14 +0.02em, small 400 12) via CSS vars --f-* at the top of App.css. Archivo, DM Sans and Caveat removed from screens (Archivo dropped from the font link). Tiro Devanagari Hindi is only a glyph fallback for Hindi text.
- Untouched: invite artwork text, pairing samples (.pairing-*, .variant), closed-card title, envelope initials.
- Dates use .g-date (guest details, host heading line). Audit + 390 shots: /app/tests/e2e/iter35_fonts.py -> /review/app-fonts-390.jpg.

## 2026-12-18 Guest colours from the look; lime and blue gone
- Lime/cobalt removed app-wide: CSS vars are now --gold (#B8821C) and --bronze (#7A4A14); .pill-lime renamed .pill-on; studio handles gold.
- Each look stores guest_colours {paper, ink, accent} (textstyle.guest_colours, stored on first guest view; CURATED_COLOURS for Maroon durbar, Palace scroll, Theatre stage, Night sky). guest_theme adds on_accent + card; fit_accent keeps accent 3:1 vs paper and its text 4.5:1.
- Guest sheet + song card: unselected = ink outline; selected/main = accent fill + check mark; event rows are pills (no blue circles); "you're in" card = card shade + accent top line.
- Test /app/tests/e2e/iter36_guest_colours.py (test invites COLmd/COLps/COLts/COLns/COLhp): 0 contrast failures, no neon. Sheet /review/guest-colours-390.jpg.

## 2026-12-18 New seasonal + birthday looks (unapproved, awaiting the user)
- Added to templates_seed.py and generated: bd-cake-top, bd-instant-photo (zoomed in once to remove an unpainted margin), bd-sprinkle-sheet,
  xm-tartan-place-card, xm-stitched-wreath, ny-midnight-watch, ny-gold-fringe. All approved=False. Guest colours stored (db + CURATED_COLOURS).
- Counts now: Birthday 9, Christmas 8 tiles (6 designs + 2 Pine and big tag versions), New Year 6. Approvals unchanged (30). Openings unchanged.
- Fixes: Midnight sparklers already edge to edge (edge pixels checked); Pine and big tag 1/2 text areas widened to the tag interiors.
- Contact sheet: /review/seasonal-birthday-new-looks.jpg.

## 2026-12-18 Record card replaces the pinned mini player
- No autoplay, nothing floats: GuestSong (PlaySong.jsx) renders only in its section under the invite as a pill record card in the look's colours:
  spinning vinyl with the couple's initials (monogram "A&R") or the party's first letters, NOW PLAYING, cleaned title + artist/film + year (songMeta in lib/youtube.js), round accent play button.
- Press play -> the 200x200 YouTube player slides out from behind the record; slides back on pause/end; clip window kept.
- SongHint "♪ the couple's / party's song is below" at the top of the details, in flow, scrolls to the card.
- Backend stores the YouTube channel as song.author (youtube_info returns 3 values). Year only appears when the YouTube title contains it.
- Test /app/tests/e2e/iter37_record_card.py: wedding + house at 390/1280 all pass.

## 2026-12-18 Songs from YouTube, Spotify and Apple Music
- backend/songs.py rewritten: parse_song detects YouTube (watch, youtu.be, music.youtube), Spotify track (+ spotify.link), Apple song / album?i=; anything else -> "Paste a link to one song." song_details pulls public title/artist/year/cover (YouTube oEmbed, Spotify oEmbed + embed page, iTunes lookup). Host can edit show_title / show_by (song_title, song_by on create).
- Start: YouTube clip window; Spotify start slider (seek only when inside what Spotify plays: unsigned guests get a 30 s preview); Apple none.
- Guest record card shared (RecordCard in PlaySong.jsx): YouTube square player, Spotify compact embed via iFrame API (lib/spotify.js), Apple embed mounted only while open; "open in ..." link; no autoplay.
- Test /app/tests/e2e/iter38_three_services.py: 28/28 at 390 and 1280. Sheet /review/record-card-three-services.jpg.

## 2026-12-18 Seasonal/birthday decisions
- Approved (pinned): Cake top, Instant photo, Tartan place card, Stitched wreath, Gold fringe, Midnight sparklers, Pine and paper (was xm-pine-tag-2, renamed).
- Removed via RETIRED_LOOKS (no invites used them): bd-sprinkle-sheet, xm-pine-tag-1, xm-pine-and-paper (also out of templates_seed).
- Midnight watch redrawn: closed engraved lid, chain across velvet (unapproved). Cake top cropped so the cake reaches every edge.
- Stitched wreath: title + tagline inside the wreath, details on the linen below the hoop (second text area 14,87.5,72,10.5).
- Approved now: Birthday 2, Christmas 3, New Year 2 (older seasonal/birthday looks were never approved).
- Guest page: "details and rsvp" sits in flow below the invite picture (.g-down-row). Song step: optional year box (song_year), auto-filled from the service.
- Review copies: /review/record-card/, /review/song-links/, /review/approved-birthday-christmas-newyear.jpg, /review/midnight-watch-closed.jpg.

## 2026-12 Record card polish
- Record card is one bordered piece: on play it grows downwards (grid-rows transition) with the service player centred inside, 16px even padding; shrinks back on pause/end/close. YouTube square 220px.
- Title: Instrument Serif 20px, text-wrap balance + last two words kept together; steps to 18/16px only if two lines can't hold it. Artist/film line DM Mono, wraps to 2 lines, no ellipsis.
- Apple: × button; "press play on the player" small DM Mono line above Apple's player inside the card.
- Record label initials 16px DM Mono on a 46px label.
- Test: /app/tests/e2e/iter39_card_polish.py (390). Screenshots in /review/record-card-polish/.

## 2026-12 Home header + "how to use"
- Home top bar: 20px Instrument Serif wordmark; "how to use" (DM Mono 14px underlined) then HostMenu ("my invites" when signed in, sign-in pill when signed out).
- Heading "Make your own invitations and RSVPs" (Display) + DM Mono body line; occasion cards unchanged.
- HowToUse.jsx: Radix dialog; bottom sheet on phones, centred panel ≥768px; 4 numbered steps with pictures from the app (/public/how-to/step-1..4.jpg, made by tests/e2e/howto_shots.py); "start making" closes and scrolls to .oc-grid.
- Test: tests/e2e/iter40_home_howto.py (20/20). Screenshots /review/home-header/.

## 2026-12 Indian wedding venues + approvals
- Indian wedding details: "main venue" (WhereField on fields.where/area/place, required) above "the events". Each event has src: "main" | "own" | <key of event above>; resolveEvents() in WeddingFields.jsx fills where/area/place before preview/submit (withMainEvent in Editor). Row "📍 place, area · change"; "change" opens WhereField for that event only. Next event switched on below an event with its own place defaults to "same as X" with a "main venue" option.
- Dates: first event's chosen date cascades (auto events = previous + 1 day); default times Haldi 10:00, Mehendi 16:00, Sangeet 19:00, Wedding 10:00, Reception 19:00. Host edits mark the event auto=false.
- Dress note collapsed under "+ dress note". "what to bring" removed from Indian wedding (frontend + backend clears bring).
- DateStrip now centres the chosen day inside the strip on every value change (no page jump). Guest .g-lock row is block (no dangling "·").
- Approved (pinned in approved_looks.json): Birthday 5, Christmas 6, NYE 6, house 5, outdoor 5, Indian wedding 5, US wedding 7 + one opening per occasion + gold background. xm-pine-tag-2 added to templates_seed (it was pinned but not seeded, would have been lost on a fresh build). Snowy window trimmed 36px left.
- Older unapproved birthday looks: Confetti pop, Midnight glam, Pastel frosting (sheet /review/older-birthday-looks.jpg).
- Tests: iter41_wedding_venues.py (390, 18/18), iter39_card_polish.py 390 + 1280 (39/39 each). Sheet tool: tests/tools/look_sheet.py.

## 2026-12 "how to use" sheet fix
- Overlay is a fixed flex frame (24px padding, no transforms); sheet = flex column: fixed head (heading + close), scrolling steps, fixed foot with "start making" (#1f1a17, cream DM Mono 14px/500, full width phones, 240px laptops).
- Step pictures replaced by hand-drawn SVGs (HowToArt.jsx, #a9853f 1.5px, cream wash, 96px). /public/how-to screenshots deleted.
- tests/e2e/contrast_checks.py: button text vs own background ≥4.5 and dialogs/sheets inside viewport; used by iter42_sheet_contrast.py at 390x844, 1280x800, 1440x800 (42/42).

## 2026-12 Four new birthday looks (host's own artwork) — awaiting approval
- bd-ruby-disco, bd-birthday-collage (text/branding removed: AI edit composited only over edited regions), bd-martini-toast, bd-gold-foil (balloon dog → gold balloons; soft cream paper panel painted in for #3b2a1a text). 1080x1920, uploaded: True, guest_colours stored on doc, house pairings by mood. Script: /tmp/up/add_looks.py (not kept).
- pin_approvals now also pins uploaded looks awaiting approval (+ font_mood, guest_colours) so a new build can't lose them.
- Removed (RETIRED_LOOKS + dropped from templates_seed): Candle glow (kept retired: 4 invites use it), Party hat collage, Cake top, Instant photo (deleted, no invites).
- Birthday public grid right now: Balloon bunch only, until the 4 new looks are approved in the studio.
- Tests: iter43_birthday_looks.py (Ruby disco full flow at 390/1280/1440 + test invite of each new look; temporarily approves in DB, reverts), iter41 now takes W H args and runs contrast/inside checks; contrast_checks.settle() waits out colour transitions.

## 2026-12 Christmas + US wedding trims
- Retired (RETIRED_LOOKS, dropped from seed, unapproved): Red velvet bow (1 invite keeps it), Snowy window, Pine and paper, Retro ornaments; US Oxblood seal (5 invites), Coastal navy (9), Night sky (3) kept retired for their invites. All retired looks set approved False.
- New generated Christmas looks awaiting approval: xm-lace-and-stripes (retro → Yesteryear, #7A1E22 on cream, p5 8.8), xm-ornament-garland (retro, #FFF6EA cream; centre darkened 20% in post so title passes 7:1, p5 8.8). CURATED_COLOURS entries added.
- US wedding approved: Stained glass, Golden sun, Rococo romance, Lace and lilies.
- Test: iter44_christmas_looks.py (390; heading check fixed for line breaks after run).

## 2026-12 New Year's Eve + birthday approvals
- Retired/deleted (no invites): NYE Midnight sparklers, Disco countdown, Confetti morning, Midnight watch, Gold fringe; birthday Confetti pop, Midnight glam, Pastel frosting (RETIRED_LOOKS + dropped from seed).
- New NYE looks awaiting approval: ny-disco-dancer and ny-gold-gown (uploaded: True, from custom art of invites uGxj2eg / iJKs69z; spaces + title_band; gown face redrawn generic via Gemini edit composited on the head only; orange paper / gold tape lightened slightly so dark text passes), ny-deco-champagne (generated, seed, spaces + title_band).
- textstyle._space_extremes: the "as designed" name colour check follows the space's tilt.
- Birthday approved (pinned): Balloon bunch, Ruby disco, Birthday collage (banknotes → red/gold ribbon curls), Martini toast, Gold foil.
- Test: iter45_newyear_looks.py (390, 30/30).

## 2026-12 Final look approvals
- Approved & pinned: Gold gown, Disco dancer (face/hair redrawn generic, details area x6 y56 w45.5 h16 = uncovered orange only), Deco champagne (painted larger cream plaque; details area x13 y78.6 w74 h13.4 → 13.1px details at 390), Lace and stripes, Ornament garland (text area widened to x19 y25 w62 h50).
- Scrapbook note retired/deleted (no invites; dropped from seed). Dusk garden: cream arched band around the pond removed (Gemini edit composited below 66%), uploaded: True, NOT approved.
- Approved totals: Birthday 5, Christmas 4, NYE 4, House 5, Outdoor 5, Indian wedding 5, US wedding 4. Sheet: /review/final-looks-all-occasions.jpg (tests/tools/look_sheet.py, SHEET_SCALE env).
- iter43/44/45 now restore each look's previous approval state after the run and log the smallest invite text size.

## 2026-12 Opening sounds (host's recordings)
- 7 recordings stored as each opening's sound_path/sound_version (pinned): doorbell, cloth flap, door creak, envelope option A, gift box lid, cork pop, candles blown.
- lib/doorSound.js: one AudioContext + master gain (mute, localStorage "kk-opening-sound-muted"), 70% per sound, decoded with the opening images, started inside the tap; scheduled on the audio clock (envelope +180 ms when the flap lifts); skips each file's quiet lead-in (no other change). stopOpeningSounds() called when the record card plays. Cake: plays on blow; unlockAudio() on pointerdown and on the mic button so a mic blow can still play.
- SoundToggle (guest-opening-sound-toggle) top-right during the opening only.
- Test: iter46_opening_sounds.py [chromium|webkit] at 390 (Chromium 27/27; WebKit timing ≈27 ms but the container's WebKit has no audio device → context "interrupted").

## Dec 2026 — "what to bring" never loses typed text
- BringList (bring / carry / meals): Enter or comma adds a chip; pasting "a, b, c" adds three; typing is added on blur, on "make my invite" and on "change text style" (Editor drafts ref + withDrafts). The blur add waits for the tap to finish so the button doesn't move mid-tap. Chips sit under the box with ×; + is kept; DM Mono hint "press enter after each item".
- "nothing, just yourselves" chip (fields.bring_none, backend forces bring=[]); the guest page shows "just bring yourselves" with no claiming.
- Tests: tests/e2e/iter47_bring_chips.py, iter47_first_item_tap.py, iter47_guest_none.py; report iteration_32.
- Opening sounds (previous task): Chrome 27/27; in iPhone emulation sounds start on time but aren't heard (no speaker on the test machine). Needs a check on a real iPhone.

## Dec 2026 — Bring-list reminders
- When a guest says "I'm in" and claims an item, the confirmation offers "add to Google Calendar" and an .ics file (Apple/Outlook). The entry has the title, the party time (3h long), the exact place, "You're bringing: X", the invite link and a reminder the day before (VALARM -P1D).
- Optional "want an email reminder the day before?" box (never required): PUT/DELETE /api/invites/{id}/reminder (X-Guest-Token); stores reminder_email, the guest's browser tz, the base URL and a stop token on the rsvp.
- Cron .emergent/crons.yml "bring-reminders" runs at 0,30 * * * * and calls POST /api/cron/reminders (Bearer WEBHOOK_CRON_SECRET, run_id is idempotent). It sends once per (party time | item) between 10am local the day before and the party start. Emergent managed email; the email has the exact address and a cancel link (GET /api/reminders/stop/{token}).
- Tests: tests/e2e/iter48_bring_reminder.py (11/11), iter48_reminder_ui.py; report iteration_33.
- Known: the 10am uses the guest's browser timezone (invites store no timezone). Email links are built from the request host, not a configured app URL.
- User confirmed the opening sounds play in Safari on Mac; no iPhone check is needed.

## Dec 2026 — Email links, party time zone, brand capitals
- APP_URL in backend/.env is the one address for every email link (emailer.app_url(); host reply email + reminders). reminder_base was removed. In production, APP_URL must be https://party-invites-knock.emergent.host.
- On create, the invite stores `tz` from its place's coordinates (or the first wedding event's) via timezonefinder. Reminders use inv.tz, else the guest's browser tz (older invites).
- Brand names keep their capitals inside lowercase labels (keep-case spans): Google Calendar, Apple / Outlook, Google Maps, YouTube/Spotify/Apple Music.
- Test: tests/e2e/iter49_party_tz.py (Tokyo invite sent after 10am Tokyo, Auckland one held).

## Dec 2026 — Link previews, favicon, birthday sample text
- GET/HEAD /api/s/{id}: preview bots (PREVIEW_BOT regex: WhatsApp, facebookexternalhit/Facebot, Twitterbot, Telegram, Slack, LinkedIn, Discord, Apple/Google/Bing…) get the tag page. Everyone else gets a 302 to /i/{id}.
  - og:title: "You're invited to <name>" (birthday "<name>'s 25th birthday", weddings "<A> & <B> are getting married").
  - og:description: date · area only. og:url and og:image use APP_URL. twitter:card is summary_large_image.
- The og image is 1200x630 (render_og, with the date added) at /api/s/{id}/preview-{hash}.jpg. The hash covers the art version, style, variant, heading, line and when, so an edited invite gets a new file name. It is stored in object storage at knock-knock/og/{id}/{hash}.jpg (invite.og_hash) plus a local cache. The old /preview.jpg keeps working.
- The QR in the tall image uses APP_URL. Share/copy/WhatsApp already use shareUrl (/api/s/).
- Home: index.html og/twitter tags via %REACT_APP_BACKEND_URL% and /og-home.jpg (Ruby disco, Palace scroll and Deco champagne fanned on gold; script /tmp/home_og.py, screenshots of the look tiles). Favicon: favicon.svg/.ico, apple-touch-icon.png, icon-192/512, manifest.json (gold-ink door on cream).
- Birthday sample text: SAMPLE.birthday.title is "Riya's 25th"; the empty Editor birthday preview uses "Riya's 25th" / "Sat 14 Feb · 8 pm".
- Note: the running backend has APP_URL injected by the platform (differs from .env). Check production og:url after publishing.

## Dec 2026 — Host can edit an invite
- PUT /api/invites/{id} (owner or manage token) uses the same build() checks as create. It keeps the id, the share link and all replies; the occasion must stay the same.
  - edit_seq goes up by one ($inc). style_in is stored so the editor reopens with the same font and position.
  - A removed claimed item goes back to the guest as nothing.
  - og/tall image names include edit_seq, so every edit makes a new preview picture.
- If the time or place changes (when_where), tell_guests_of_change emails in/maybe guests who have a reminder_email. Each is marked moved_pending first; the half-hourly cron retries failures. Idempotency key: moved-<rsvp>-<seq>. The email has "update my calendar": /api/reminders/calendar/{stop}.ics (UID <id>@knockknock, SEQUENCE edit_seq). The guest .ics uses the same UID and SEQUENCE. Reminders follow the new time (the key includes when).
- Frontend: /make/:occ/:tpl?edit=<id> (EditorPage wrapper loads /manage/{id}; headline "Edit your invite", button "save changes"). "change look" goes to /make/:occ?edit=<id> (no tabs or occasion pills) and the tiles add &from=look, so the typed changes come back. The party and party-list queries are refreshed after saving. Edit links are on /parties rows (party-edit-N) and the party page (party-edit).
- Tests: tests/e2e/iter50_edit_invite.py (12/12), iter51_edit_invite_ui.py; report iteration_34.
- Known: guests who only said "maybe" can't give an email (the email box needs a claim), so they get no change email unless they gave one earlier.

## Dec 2026 — Home occasion cards
- Each card has its own paper colour and a fine SVG grain (.home .oc-<id> --oc-bg/--oc-ink). Cream text on pine and red; all text at least 7:1 contrast.
- The opening photo sits in front (60% of a 40%-wide art column on laptops, 42% on phones), with two approved looks of the occasion fanned behind at -8°/+6° (Home.jsx Fan).
- components/home/OpeningPeek.jsx: a 1 s silent peek built from the opening's own image pair and text_areas crops (door swing, cake crossfade, gift lid/bow, blanket corner, doors part with marigold tint, envelope flap, cork). It plays on hover where the device can hover, or once in view on phones, and not at all with reduce motion.
- Review: /review/home-cards/ (first-screen-390/1280, all-cards, peeks-hover-1280.webm, peeks-scroll-390.webm, peeks-mid-frames.jpg).

## Dec 2026 — Card liner patterns and page background
- public/patterns/<occasion>.svg: 260px tiles of 1.5px line motifs in the card colour about 10% darker (lighter on pine and red), with varied size and angle, outlines only.
  - Home.jsx sets --pat inline; CSS url() in App.css can't take /public paths in CRA.
  - .oc-card::before shows the tile, masked transparent from the left edge up to --fade (54% on phones, 48% on laptops) and full by +14%, so the text sits on plain colour.
- Background: body.pearl::before is fixed with height 100lvh, so the page has no edge anywhere.
- Review: /review/home-patterns/ (first-screen-390/1280, bottom-of-page-390/1280/1920).
- Patterns v2: made by scripts/make_patterns.py. Tiles are 340px (300px on phones) with 7 motifs of 36–56px, stroke 1.5px (non-scaling), in a shade 18% darker than the card (18% lighter on pine and red).
  - The pattern covers the whole card. Only the text has a calm patch: .oc-text::before in card colour + grain, feathered at the edges; .oc-text hugs its content.
  - US wedding: lace.svg and lace-bottom.svg scallops run along the top and bottom edges.
- Seasonal card liner switches with the season kind: christmas.svg (bells, holly) until 26 Dec, then new_year.svg (coupes, stars). Same date rule as the seasonal opening (useHomeOpenings).

## Dec 2026 — Printed card tiles (awaiting the host's approval)
- Six 1024px tiles (kind "pattern", id pat-<occasion>, uploaded=True, approved=False), stored in object storage and pinned in approved_looks.json. Made with the image tool, then scripts/make_print_tiles.py:
  - turns each into two shades only: the card colour plus a 25% darker one (lighter on pine and red);
  - makes the edges seamless with a half-shift blend;
  - adds paper grain and uneven ink.
- scripts/add_pattern_tiles.py loads them.
- Studio: "Home card patterns" group (PatternCard). Approving keeps one per occasion. GET /api/patterns returns the approved tiles; ?preview=1 returns the ones awaiting approval (the home page with ?patterns=preview, for review).
- Home: a card with an approved tile gets .has-tile: the tile at 512px on phones and 717px on laptops, plus a plain rounded panel in the card colour with blurred edges (box-shadow) behind the text. Without one, it falls back to the line SVG pattern. The seasonal tile mixes Christmas and New Year motifs, so it doesn't switch by date.
- Review: /review/home-patterns/printed-tiles-sheet.jpg, printed-first-screen-390/1280.jpg, printed-bottom-of-page-*.jpg
- Approved card tiles: Indian wedding, Seasonal, Birthday, House party, US wedding. Outdoor party (v2) is waiting for the host's approval.
  - Outdoor v2: plain suns. The checks print at 40% ink (about 10% darker than the sage) and the motifs at 25%.
  - make_print_tiles.py PERIOD cuts house_party (512, laid 2x2) and outdoor (736x684) on their exact repeat instead of blending, so nothing doubles at the joins. add_pattern_tiles.py takes a list of occasions and keeps existing approvals.
- Text area on tiled cards: .oc-text::before is a plain card-colour veil at 0.67 opacity, inset -80px, feathered over 80px with intersecting linear masks, so the print sits at 1/3 strength behind the text. No blur.
  - Lowest contrast is house party cream on red at 1/3 print: 6.2:1, so no card needs the crisp panel.
- Outdoor tile v3 (Dec 2026): ditsy wildflower print (daisies, buttercups, cornflowers, clover, ferns, grasses, a few bees and butterflies), two shades of sage, cut on its exact 512px repeat and laid 2x2. Named 'Ditsy wildflowers' and waiting for the host's approval (the gingham tile was never approved and has been replaced). Review: /review/home-patterns/outdoor-wildflowers-390/1280.jpg
- All six card tiles approved (outdoor 'Ditsy wildflowers' approved by the host, Dec 2026).

## Dec 2026 — YouTube song starts from the opening tap
- Root cause: since the pinned mini player was removed (commit c4633de), nothing started the song from the opening. The openings already called onTap, but Guest.jsx no longer passed it, and the YouTube player was only made inside the record card after the invite opened.
- lib/songPlayer.js: a single player, made when the invite loads (prepareSong), in one iframe (.yt-float appended to body; it is never re-parented, which would reload it). On ready it is cued with cueVideoById(start/end).
  - songFromTap() runs first in every opening tap and calls unMute + setVolume + playVideo synchronously. If the player isn't ready yet, it plays on ready.
  - If not playing after 1.5 s (6 s while buffering), or if YouTube started it muted, phase = needtap: the record card opens and its play button keeps pulsing with "tap to play our song". Error 100/101/150 → blocked.
  - Position: 200x200 in the opening scene's bottom-right corner (z 60). Once the invite opens, attachSlot slides it (CSS transition) into the record card's .yt-slot, using document coordinates updated every 200 ms. It is hidden when the card is closed.
  - The opening sound plays over the song. SoundToggle also mutes and unmutes the song. If the guest has muted, the song doesn't start from the tap.
- Spotify and Apple: the record card's play button pulses 3 times when the invite appears (.rc-play.is-pulsing).
- .has-song moves the door hint and cake hint to the left of the corner player.
- Test: tests/e2e/iter52_song_on_tap.py [chromium|webkit|iphone]. playVideo is called 4–15 ms after the tap with the tap still active (65–71 ms on the first two iPhone-emulation runs, still active).
  - YouTube refuses playback from this test server for every video (error 150, its bot check), so real start times can't be measured here.
  - Keep test screenshots out of frontend/public while tests run: writing there reloads the page.
- Player never over the invite: each opening calls dockSongBy(ms until its invite grows in) right after the tap.
  - The player slides just below the screen (mode "dock") as soon as it starts playing, or at the latest so the slide (120–700 ms) ends before the enter/fade stage. After onOpened, attachSlot moves it into the record card (still below the fold).
  - Test: tests/e2e/iter53_player_never_over_invite.py, 28/28 (7 openings × normal and reduced motion).
- Opening polish (Dec 2026):
  - YouTube player: opacity 0 (still on the page, cued) until the opening tap. songFromTap makes it visible in the corner synchronously, then unMute + playVideo.
  - The opening tap waits (guest sees "one moment…", data-testid guest-opening-wait) until the opening's pictures and the invite art are decoded (lib/decode.js useDecoded, img.decode()) and the player is cued (useSongReady, at most 5 s more).
  - Img paints already-decoded pictures at once (no fade). .g-invite no longer fades in, so the open goes straight to the invite with no blank frame.
  - Test: tests/e2e/iter54_no_blank_frame.py (slow 4G + 4× CPU, 7 openings × 390/1280): 84/84. iter53 regression: 28/28.
  - Review: /review/opening-transition/*.webm
- Slow-connection invite (Dec 2026):
  - public/index.html #boot: a dark screen with the gold door and "knock knock", painted with no script. It is removed at once on non-/i/ routes. Guest recolours it to the invite's deep colour and calls window.hideBoot() once the closed picture is decoded; Guest renders nothing until then.
  - Code split: App.js lazy-loads every page, plus MakerShell (Clerk + PearlLayout) and GatedPage. The guest opening kind is lazy (OPENINGS, prefetched when the invite arrives). The sheet below the invite (components/guest/GuestBody.jsx) is lazy and prefetched when the picture shows. ClosedCard moved to its own file.
    - Invite page JS: before 241 KB in one 812 KB file (compressed), after 143 KB in 8 files. CSS is unchanged at 26.5 KB.
  - Pictures: /api/art/{id}?w=828 and /api/art/{id}/out?w=828 return a WebP copy at quality 70, cached in /tmp/knock_phone_art (Indian doors 745→246 KB, open 600→186 KB, invite 426→97 KB). The guest page always uses them, since the opening and the invite never show wider than a 430px column.
  - Order: closed picture first, then open + invite pictures, then the YouTube player. The tap waits for all the pictures plus at most 2 s for the player.
  - If the player isn't cued at the tap, nothing shows in the corner. When it's ready it shows and plays if still in the opening; otherwise the record card shows "tap to play our song".
  - Slow 4G + 4× CPU (local production build, iter54 with GUEST_BASE): first screen 0.5–0.6 s, picture 3.5–5.1 s, tap 6.7–9.4 s. 112/112. iter53 28/28.
  - Review: /review/opening-slow4g/*.webm

## 2026-12 Slow-4G opening: three last fixes (preview only, not published)
- Loading screen now only goes once the opening itself is mounted and laid out (BootDone in the same Suspense); html/.guest-door/.phone use the invite's deep colour, so nothing light shows between loading screen and door.
- Closed scene drawn whole on its first frame: Indian doors get the full closed photo under the leaves; open-photo layers render only once decoded; envelope's closed scene (cut from its open photo) gates the loading screen; house door leaf/front layers are compressed WebP (?w=828, 2.2 MB PNG -> 33 KB) and gate the loading screen.
- Hint shows with the door. Taps are never ignored: an early tap plays the opening sound (preloaded with the invite) and starts/queues the song, the tap target shimmers (is-pending), and the opening begins the moment the pictures are decoded. The old 2 s YouTube wait / "one moment…" removed; the player box stays invisible while docking unless shown.
- Tests: /app/tests/e2e/iter55_early_tap.py (114 checks pass), iter54 regression (112 pass). Review clip: /review/opening-slow4g/indian-wedding-opening-390px-slow4g-early-tap.webm
