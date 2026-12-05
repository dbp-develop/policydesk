# Stage 14 Gate C review (independent)

Reviewed: 2026-12-05 (Australia/Melbourne).  
Scope: Gate A Vic data on `main` via #35 (`ef96218`) + Gate B Results UI in PR #37 (`cursor/vic-results-mode-e7e6` @ `a90eece`, open at review time; includes Gate A).  
Method: validators; `members.json` ↔ `vic_official.json` ↔ `vacancies.json` cross-check; photos/socials validators; static review of Gate B HTML/CSS/JS; headed browser smoke of Results UI (desktop + ~390px).  
Product code: not changed by this review.

## Verdict

**Pass with one accessibility finding** (deep-link / dedicated skip-link does not scroll to the board). Neutrality, licence/credit, no copied bios/photos, and Parliament-sourced sitting-vs-vacant rules hold. No invented winners found.

## 1. Neutrality across parties

- **Pass.** Results board uses brand navy/saffron/off-white only. Party shown as short **text** labels (`party_short` / party name). No party colour swatches, badges, or map fills by party in Gate B CSS/JS.
- Council chamber note states “Party shown as a short text label only — no party colours.”
- Sitting members span ALP, Liberal, Nationals, Greens, and minor parties from Parliament data; vacant seats labeled “Vacant” / “N vacant places” in italic text (not colour-only). Vacant rows use dashed borders in addition to the text label.
- Board and election note language disclaims live tallies / swing / media calls; no “leading” or percentage UI.
- Results toggle is Victoria-only (`resultsMode`); Federal/NSW hide the control and board (verified in browser).
- **Minor note (not a neutrality fail):** Libertarian short label renders as `LIB-TARIAN` and can wrap beside Liberal `LIB` on narrow screens — readable but easy to misread; still text-only and source-derived.

## 2. Licence / credit compliance

- **Pass for Gate A + Gate B scope.**
- File/meta: `data/members.json` `source` = Parliament of Victoria; `source_url` = `https://www.parliament.vic.gov.au/members/`; `last_updated` = 2026-12-05. `vic_official.json` `fetched_at` = 2026-12-05T05:16:46+00:00 (UTC).
- Every sitting member record has `source: Parliament of Victoria`.
- Vic Commons photos in `data/photos.json`: **53** of **101** sitting IDs; each has `licence`, `creator`, `licence_url`, `commons_url`, `local_path`. **No** `parliament.vic.gov.au` photo URLs. Remaining **48** use initials in list cards (Gate A did not add portraits).
- `validate_photos_socials.py`: OK (359 photos site-wide with licence/creator/Commons/local copy).
- Results board itself renders **no** images and **no** photo credits (text board only) — no new credit surface required there.
- Results “Data as of” + source link + Parliament + VEC link-only attribution present in UI.

## 3. No copied biographies / parliament photos

- **Pass.** Member JSON fields are directory facts only (name, party, chamber, seat, official URL, source, dates). No biography / about / description fields; no long narrative strings.
- Member `photo_url` / `photo_credit` / `photo_licence` all null on Vic sitting records; portraits only via Commons pipeline + local copies, not hotlinked parliament portraits.
- Gate B Results board: no `<img>`, avatars, or bio text — names, party labels, Profile links (Assembly), vacant labels only.

## 4. Data matches Parliament of Victoria source rules (no invented winners)

- **Pass.**
- Counts: sitting **68** Assembly + **33** Council (=101); vacant **20** Assembly + **7** Council (=27). Fill: 68+20=88; Council regions each total 5 places. Brunswick remains in `data/vacancies.json`.
- `validate_members.py`: OK (Vic fill lines match above).
- Cross-check: every official list entry matches a member by **name + chamber** with identical party / electorate / region / profile URL. Three stable ID slug differences vs URL slug (`danny-o-brien` vs `danny-obrien`, `nick-mcgowan` vs `nicholas-mcgowan`, `rikkie-lee-tyrrell` vs `rikkielee-tyrrell`) — same people, URLs point at Parliament pages; not invented members.
- Vacancies: no person named as winner; reasons state seat/place not yet on Parliament current list and “winner not invented”. No sitting/vacant seat overlap in Assembly.
- Gate B board builds only from loaded `members.json` + vacancies rows; no VEC scrape; UI copy states link-only for VEC. Browser smoke: summary counts 68/20 and 33/7 match directory.

## 5. Accessibility basics (Results UI)

- **Mostly pass; one issue.**
- **Pass:** `lang="en-AU"`; Results in `role="group"` view toggles with `aria-pressed`; Results `hidden` when off; section `#vic-results` has `aria-labelledby` + `tabindex="-1"`; chamber subsections `aria-labelledby`; heading hierarchy h2 → h3; `#count` status updates for Results; Profile links include visually-hidden name context; focus rings visible on List/Map/Results; vacant state not colour-only; mobile ~390px: no horizontal overflow, stacked rows readable; `prefers-reduced-motion` rules remain in stylesheet.
- **Finding (a11y):** Opening Results via `#vic-results` or the dedicated skip link “Skip to Victoria results board” switches to the Results view but **does not scroll** the board into view (page stays at top; focus can remain on `body`). Clicking the Results toggle does bring the board into view. Pre-existing pattern also rewrites the **first** skip link’s `href` by view (`syncSkipLink`), so its visible label (“Skip to find my seat”) can disagree with the destination when Map/Results is active — Gate B extends that pattern for Results.
- **Minor:** sticky view bar + long Results status line consumes substantial vertical space on small screens; Council rows omit Profile links (Assembly has them) — consistency, not a blocker.

## Proof commands run

```text
python3 scripts/validate_members.py          → OK (Vic 68+20 / 33+7)
python3 scripts/validate_photos_socials.py    → OK
```

Browser smoke against Gate B worktree at `http://127.0.0.1:8765/` (artifacts under `/opt/cursor/artifacts/stage14-gate-b-a11y/`).

## Suggestions (out of scope — do not block Gate C)

- Fix `#vic-results` / dedicated skip-link to focus **and scroll** `#vic-results` into view; avoid rewriting the first skip link’s label/target mismatch.
- Consider a clearer Libertarian short label than `LIB-TARIAN` if Parliament/`party_short` mapping allows.
- Optional: Council Profile links for parity with Assembly.

## Reviewer note

Findings above are unedited for the owner. No product code was modified in this Gate C pass.
