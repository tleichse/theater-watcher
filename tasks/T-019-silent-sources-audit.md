# T-019: Audit the sources that are reached but never produce anything

**Origin:** [IDEAS.md, 2026-12-11](../IDEAS.md#2026-12-11). Status and area are in [TASKS.md](../TASKS.md).

## Original ask
> in the collecting part of the search, are we doing everything we can to ensure we get all the
> new listings from the websites? Is there also a way to get instagram posts, for example from
> "+umcasting", an instagram page in Portugual or from "gepac"? I am afraid that we could not be
> getting all the listings that exist because of policies of webistes or beacuse we are not
> looking close enough or going to the relevant subpages inside the webiste. What do you
> propose?

> let's do 1, 3, 4, and then 2 (i would need to work on a lot for this last one)

This task is proposal 4 of the reply: tell "nothing to find" apart from "looking in the wrong place".

## Repo context
- The 2026-12-09 collect reached 286 active sources that have never produced a listing; 220 of
  them are in `producers.csv`.
- `site_watch` reads the homepage, its feed, up to 3 sections picked by name and only the first
  page of each, and follows links whose text or last address segment matches
  `INSTITUTION_KEYWORDS` ([T-016](T-016-silent-sources.md)).
- Many producers and agencies don't post calls publicly at all
  ([T-012](T-012-film-school-sources.md), [GROWTH](../GROWTH.md)).

## Proposed approach
1. Draw a sample of ~30 silent sources across groups (more from venues, companies and casting
   agencies, where calls are likelier).
2. For each, check by hand (search `site:… audição OR casting OR formação`, and the site itself)
   whether it ever posted a call, and where.
3. Classify the misses: no calls at all, calls on social media only, calls in a place
   `site_watch` doesn't read (deeper section, pagination, PDF, different wording).
4. Change `site_watch` only for misses that recur; set `collect=no` on sites that are clearly
   brochures, to save run time.

## Acceptance criteria
- [x] The sample and the verdict for each are recorded here.
- [x] Any crawler change is backed by at least two sites it fixes, with tests.
- [x] The before/after share of sources that ever produced a listing is recorded.

## Implementation
- **Baseline (2026-12-11 12:11 report):** 278 of 579 active sources (48%) had ever produced a
  listing; 301 had not (186 producers, 51 companies, 16 dubbing, 15 venues, 15 festivals, 11
  casting, 3 funders, 3 schools, 1 other).
- **How it was checked** (scratch scripts, not kept): each sampled homepage was fetched with the
  collector's `Fetcher` and its links, sections, feed and social links listed; then the
  organisation was searched by name for calls. The search engine ignored `site:`, so step 2's
  `site:` queries were replaced by name searches. A second pass fetched all 301 silent homepages
  for redirects, portals and dead pages.

### Sample and verdicts (31)
Verdicts: **none** (no calls anywhere found), **social** (calls or sign-ups on Instagram or in an
app), **elsewhere** (calls published by a partner venue, a council or the press), **missed** (the
site has calls that `site_watch` didn't reach), **dead**, **network** (not reachable from the work
network; not judged).

| Source | Kind | Verdict | Note |
|---|---|---|---|
| pr-artist-key | casting | none | Booking roster for DJs, hosts, dancers |
| pr-da-banda | casting | none | Modelling agency; "scouting" is a standing sign-up form |
| pr-good-casting-lda | casting | social | Landing page for its app; calls live in the app and on Instagram |
| pr-sea-agency | casting | none | Wix roster |
| pr-toolbox-portugal | casting | none | An equipment rental shop, wrongly listed as casting: `collect=no` |
| pr-netcast | casting | social | Roster and a standing "Registration" form; Instagram |
| co-mala-voadora | company | none | Agenda on Viral Agenda; no calls found |
| co-teatro-da-cidade | company | elsewhere | Its 2026 workshop was on Theatro Circo's agenda, not its site |
| co-baal-17 | company | none | Redirect stub already followed (T-016) |
| co-cao-solteiro | company | none | Portfolio site |
| co-teatro-do-vestido | company | none | Blog read through its feed |
| co-seiva-trupe | company | none | News section read |
| co-teatro-de-marionetas-do-porto | company | elsewhere | Its masterclass was announced by FIMP and Porto's agenda |
| co-pe-de-vento | company | none | Brochure |
| co-acta-a-companhia-de-teatro-do-algarve | company | elsewhere | Past workshops announced by Albufeira council and the regional press |
| co-causas-comuns | company | none | |
| ve-teatro-das-figuras | venue | elsewhere | Agenda only; its open calls (Supracasa, Ciclo Emergente) were posted by Theatro Circo and the press |
| ve-teatro-virginia | venue | network | SSL error |
| ve-tempo-teatro-municipal-de-portimao | venue | dead | Placeholder image: `collect=no` |
| ve-casa-das-artes-de-vila-nova-de-famalicao | venue | none | Menu links are JavaScript `onclick`s; agenda only |
| ve-teatro-iberico | venue | none | |
| ve-teatro-tivoli-bbva | venue | network | Timeout |
| ve-festival-de-almada | festival | none | A course appeared only in the press |
| ve-festival-de-marionetas-do-porto-fimp | festival | missed | Redirects to `2026.fimp.pt` (fixed), but that is a JavaScript app with no sitemap |
| ve-curtas-vila-do-conde-… | festival | **missed** | Many calls on `festival.curtas.pt`, a different host from the portal we had; its cards' addresses have no accents. Both fixed |
| ve-queer-lisboa-… | festival | none | News section read |
| pr-112-studios | dubbing | none | Services brochure |
| pr-psb | dubbing | none | JavaScript app |
| pr-plural-entertainment | producer | dead | Empty page; Plural is collected as `plural-casting`: `collect=no` |
| pr-take-5 | producer | none | Redirects to a provisional Wix site |
| pr-minho-film-commission | funder | none | News read; location brochure |

**Tally:** none 19, elsewhere 4, social 2, missed 2, dead 2, network 2. Companies and producers
that never produced anything mostly have nothing to find; the calls they do run are announced by
the venue that hosts them or by the press.

### All 301 silent sources: redirects, portals, dead pages
- 16 homepages redirect to another host. 8 link to sibling subdomains, but only Curtas is a real
  portal (the rest are webmail, login or hosting links). About 15 are dead (404, 5xx, parked,
  empty, placeholder). SSL errors and timeouts were left alone: on the
  work network they are usually the filter (GOTCHAS).
- `teatronacional21.pt` now redirects to an online casino: website blanked in `companies.csv`.

### Crawler changes (each backed by two or more sites, with tests)
1. **Follow a homepage that moved to another host** (`Fetcher.last_url`, used by `site_watch`):
   FIMP, FEST (`site.fest.pt`), Loop Audiovisual (`loopstudio.pt`), Skynet, Southwest, Creative
   Lemons, 7 Sentidos. Test: `test_site_moved_to_another_host_is_read_where_it_landed`, red on the
   old code.
2. **Ignore accents when matching keywords** (`base.matches`): an address has none. On today's
   homepages this adds real pages on Curtas, ACT (2027 multicamera course), Voices Media
   (`/audicoes-de-voz`), Monstra (`/inscricoes/`), Mente de Cão (residencies), Meridional (labs),
   FITEI (training modules) and others. It also surfaced two noisy stems, now tightened: `\bformaç`
   ("Informações" had matched even before) and `seleção` ("filmes selecionados"). Test:
   `KeywordTests`, red on the old code.

### Data changes
- Curtas's address is now `festival.curtas.pt` (the portal case).
- `collect=no` on 11 dead or wrong sites, recorded in the list READMEs; Teatro Nacional 21 blanked.

### Before and after
- **Before** (12:11 report): 278 of 579 active sources (48%) had ever produced a listing.
- **After** (full collect, 2026-12-11 18:01, 67 min): **283 of 568 (50%)**. 274 new listings
  from 71 sources. Six sources produced their first listing: Curtas, FEST, Loop Audiovisual, Midas
  Filmes, Quartel das Artes and United Art Movement. The denominator fell by the 11 sources set to
  `collect=no`.
- FIMP still yields nothing: the redirect is followed, but `2026.fimp.pt` is built in JavaScript
  with no sitemap.

### Not done
- Calls posted by partner venues and the press ("elsewhere") are a sourcing question, not a
  crawler one: the hosting venues (Theatro Circo, Rivoli) are already sources.
- "social" ties into [T-020](T-020-instagram-accounts.md).
