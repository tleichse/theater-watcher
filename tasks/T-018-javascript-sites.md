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
- Which of the ~50 matter enough to get their own source? To be answered by listing them with
  their kind and last activity.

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
- [ ] GEPAC's notices are collected, or the reason they can't be is recorded.
- [ ] Every JavaScript-built source on the list has a verdict (API source added, not worth it, or
  needs a browser).
- [ ] Tests for any new adapter.

## Implementation
