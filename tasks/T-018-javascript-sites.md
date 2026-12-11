# T-018: Read sources whose pages are built in JavaScript

**Origin:** [IDEAS.md, 2026-12-11](../IDEAS.md#2026-12-11). Status and area are in [TASKS.md](../TASKS.md).

## Original ask
> in the collecting part of the search, are we doing everything we can to ensure we get all the
> new listings from the websites? Is there also a way to get instagram posts, for example from
> "+umcasting", an instagram page in Portugual or from "gepac"? I am afraid that we could not be
> getting all the listings that exist because of policies of webistes or beacuse we are not
> looking close enough or going to the relevant subpages inside the webiste. What do you
> propose?

> let's do 1, 3, 4, and then 2 (i would need to work on a lot for this last one)

This task is proposal 3 of the reply: GEPAC and the other sites a plain fetch reads as empty.

## Repo context
- [T-016](T-016-silent-sources.md) found ~50 sources whose homepage is built in JavaScript (React,
  Next, Nuxt, Wix, frames), so `site_watch` sees no links. A headless browser was left as a
  decision; a sitemap fallback was tried and found too thin (6 of 30 sitemaps had a matching page).
- GEPAC (`gepac.gov.pt`, Fundo de Fomento Cultural notices under `/fundo-fomento/avisos`) was
  researched in [T-002](T-002-casting-sources-research.md) and isn't in any CSV, because it is a
  Nuxt app.
- EPTC was solved the same way this task proposes: its WordPress posts API (`wordpress` adapter).

## Open questions
- ~~Which of the ~50 matter enough to get their own source? To be answered by listing them with
  their kind and last activity.~~
  **Answer (2026-12-11):** none needed one. See *Implementation*: GEPAC is covered through
  Cultura Portugal, and the remaining sites show no calls even when rendered in a browser.

## Proposed approach
1. List the JavaScript-built sources still silent, with kind and region; pick the ones likely to
   post calls (plus GEPAC).
2. For each, open it in a browser and look at the requests it makes: a JSON or CMS API (WordPress
   REST, Nuxt payload, Wix data, Strapi…) that holds the posts.
3. Where an API exists, add a source on an existing adapter (`wordpress`) or a small generic JSON
   one, following the adapter shape.
4. Only if several important sites have no usable API, propose a headless browser (Playwright) as
   a separate decision.

## Acceptance criteria
- [x] GEPAC's notices are collected, or the reason they can't be is recorded.
- [x] Every JavaScript-built source on the list has a verdict (API source added, not worth it, or
  needs a browser).
- [x] Tests for any new adapter. (No new adapter; the sitemap fallback and the keyword fix have tests.)

## Implementation
- **Audit (2026-12-11, scratch script, not kept):** 313 active sources had never produced a
  listing; 160 of their homepages showed fewer than 8 own links to a plain fetch (93 producers,
  23 companies, 13 dubbing, 9 venues, 5 casting, 4 festivals, plus others). Markers: Wix,
  Squarespace, Framer, Next, Nuxt, React roots, framesets, and WordPress sites whose posts API was
  years old (Nova Europa 2017, Teatro da Cidade 2019, Filipe La Féria 2021).
- **GEPAC:** a Nuxt app fed by a CMS API on `masterlink.pt`; its CloudFront answers non-browser
  clients with "Request blocked" (GOTCHAS). Not worked around. Its notices are listed on
  **Cultura Portugal** (*Criar › Apoios*), which is server-rendered and allows crawling, so a new
  `cultura-portugal` source (`html_list`, filtered to the Artes, Teatro, Cinema, Apoios and Outros
  categories) collects them along with ~45 other Ministry-listed calls. First run: 23 listings,
  6 new actions (GEPAC's internationalisation programme, GDA's training-abroad support, Rede Azul,
  BOUNCE#6, ART'INATEL, RAMA) and 3 duplicates of actions already found elsewhere. Its pages'
  first `<h1>` is a sidebar heading ("Sugestões de Agenda"), so the stored titles are wrong; the
  text is right and extraction reads the text, so it was left.
- **Sitemap fallback in `site_watch`** (diverges from the plan, which expected per-site APIs):
  when a homepage has fewer than 8 own links, `/sitemap.xml` (and up to 6 nested sitemaps) is read
  and its addresses join the link pool, matched by last segment like any link and eligible as
  sections. On the 161 affected sources the first run took 20 minutes and brought 34 listings
  from 12 sources that had never produced one (Teatro do Frio, Contrapeso, FICSAM, Teatro Praga,
  Maratona, TEC, Razões Pessoais, Casa da Criatividade, and a few producers' portfolio pages);
  all were past workshops or not opportunities, so 0 actions. The value is future pages: a new
  "audições" or "workshop" page on such a site now shows up through its sitemap. Later runs cost
  one or two extra requests per affected site. Squarespace pages found this way can still read as
  empty (Teatro do Frio's /oficinas), since their content is rendered in the browser.
- **Keyword fix:** `ator`, `atriz`, `actor`, `actriz` are anchored with `\b`; `atriz` matched
  "Beatriz" in a sitemap (GOTCHAS, recurrence of the stem entry).
- **Headless browser: not added.** Six of the likeliest remaining sites were rendered in Chrome
  and their links counted: Teatro do Elefante (20 links), Camisola Preta (15), A Moagem (20),
  Papaya (1), TEMPO Portimão (0, navigation without links) and FIMP (0; it also redirects to a
  yearly subdomain, `2026.fimp.pt`). None linked a call, audition or training page. A browser would
  add a heavy dependency for no listing seen so far, so the verdict for the remaining 148 silent,
  few-link sources is "no reachable calls"; whether they post calls anywhere (social media) is
  [T-019](T-019-silent-sources-audit.md)'s question. Coffeepaste stays on the daily task
  ([T-017](T-017-coffeepaste-no-gaps.md)) instead of browser paging.
- Tests: 2 new (sitemap read when links are few, skipped otherwise) and the keyword test extended
  ("9 beatriz pereira" must not match; red on the old keywords, green now); 101 pass.
