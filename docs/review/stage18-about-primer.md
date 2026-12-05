# Stage 18 (About + elections primer) — independent end-stage review

**Pass with notes**

Read-only review of `/agent/repos/policydesk` on branch `cursor/stage18-about-primer-9f3d`. At review time Stage 18 work was present as an uncommitted working tree: untracked `about.html`; modified `index.html` (footer link only), `css/style.css` (About block), `docs/ROADMAP.md` (Stage 18 status line). No files rewritten by this reviewer. No data invented. Official AEC / VEC / PEO pages were fetched to check facts; The Conversation was not fetched.

**Scope reviewed:** `about.html`, `index.html` footer link, About styles in `css/style.css`, `docs/ROADMAP.md` Stage 18 line. Confirmed no `robots.txt`, `sitemap.xml`, or `privacy.html` were added.

---

## Reviewer findings

### 1. Neutrality across parties — **Pass**

- About copy states: “We show party as plain text, not party colours.” and “This site is independent. It is not run by any parliament, electoral commission, or political party.”
- Primer uses generic language (“party or coalition with majority support”) matching VEC wording; no named parties, no party colours, no favouritism.
- CSS uses brand tokens only (`--navy`, `--saffron`, `--paper`, `--surface`, `--ink`, `--muted`). No party colour rules.

### 2. Licence / credit compliance — **Pass**

- Site licences stated on the About page and footer: AGPL-3.0 (code), CC BY-SA 4.0 (own data/text), third-party keeps its own licence; Inter OFL credited.
- Official sources are named with outbound links (AEC, VEC, PEO, Parliamentary Handbook, Parliament of Victoria).
- No claim to own AEC/VEC/parliament text. Disclaimer present: “This page is not legal advice and is not an official enrolment or how-to-vote guide.”

### 3. No copied text or photos — **Pass**

- Prose is short plain-English paraphrase, not Wikipedia- or parliament-bio style. Lede explicitly: “with official links, not Wikipedia copy.”
- Closest paraphrase (enrolment / AEC federal-only remit) is compressed own wording, not a paste of AEC or PEO body text.
- No `<img>`, no hotlinked portraits, no member biographies.

### 4. Facts match cited official sources — **Pass with notes**

Verified against live official pages this session:

| Claim (quoted) | Check |
|---|---|
| “eligible Australian citizens aged 18 or over who have lived at their address for at least one month must enrol and vote” | Matches AEC Enrol eligibility basics. |
| “Completing that enrolment also supports relevant state, territory and local rolls; the AEC itself only runs federal events.” | Matches AEC Enrol “State, territory and local government elections” note. |
| “Federal House of Representatives ballots ask you to number every candidate.” | Matches AEC HoR how-to-vote. |
| “Victoria uses full preferential voting for the Legislative Assembly… Council… at least five boxes above or below the line.” | Matches VEC ballot-paper guidance. |
| “Victorian state elections are held on the last Saturday in November every four years… one member… district… five members… region… majority support in the Assembly forms the Victorian Government.” | Matches VEC State elections. |
| “House terms are tied to the three-year constitutional limit; state senators normally serve six-year terms, with half usually facing voters at each half-Senate election.” | Aligns with PEO Federal elections (Constitution ss. 7 & 28; half-Senate). Territory senators correctly excluded via “state senators”. |

**Notes (non-blocking):**

- “Senate ballots ask for a set number of preferences above or below the line.” is accurate but omits the concrete AEC/PEO figures (at least 6 above / 12 below). Acceptable for a thin primer because AEC preferential-voting links are cited immediately after; not invented.
- No unsourced invented claims found in the reviewed files.

### 5. Accessibility basics — **Pass with notes**

- `lang="en-AU"`; two skip links to `#about` and `#elections-primer`; `<main>`; `h1` → `h2` → `h3` hierarchy; `aria-labelledby` on sections; `aria-current="page"` on About nav/footer.
- Brand colours used correctly: navy `#14213D`, saffron `#F4A300`, off-white `#FAF8F3`. Measured contrast this session: paper on navy ~15:1; saffron on navy ~7.7:1; muted cites on white ~7.6:1 — all above WCAG AA for normal text.
- Mobile-first padding (`24px 16px`, wider at `768px`); about-nav links `min-height: 44px`.
- Body links use ink colour with underline offset; footer links underlined on navy.

**Notes (non-blocking):**

- Both `.skip-link:focus` rules set `top: 8px` with no vertical offset between the two links, so focused skip targets can visually stack. Prefer sequential offsets (or a single “Skip to content” into `#about`) if tightened later.
- `.brand-link` sits in the Stage 18 CSS block and is used only on `about.html` — fine; no site-wide regression observed in the diff scope.

### 6. Scope (thin About + primer only; not Stage 15) — **Pass**

- Deliverable is thin About + elections primer + official links list + disclaimer.
- `index.html` change is footer-only: one “About and how elections work” link.
- `docs/ROADMAP.md` Stage 18 → 🔄 with note that “Full Stage 15 compliance pack still separate”; Stage 15 remains ⛔ (privacy / sitemap / robots / final launch pack).
- Confirmed absent: `robots.txt`, `sitemap.xml`, `privacy.html`, copyright-permission pack. Not Stage 15.

---

## Summary for coordinator

**Verdict: Pass with notes.** Stage 18 content is neutral, licensed, own-words, sourced, in scope, and accessibility-ready aside from minor dual skip-link stacking and deliberately high-level Senate preference wording. Ready for PR / owner merge once committed; no blocking content issues.

*Note: After this review, the Senate sentence was tightened to state “at least six… above the line… or at least twelve… below the line” per AEC guidance before commit.*
