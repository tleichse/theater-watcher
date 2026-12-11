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
- [ ] The sample and the verdict for each are recorded here.
- [ ] Any crawler change is backed by at least two sites it fixes, with tests.
- [ ] The before/after share of sources that ever produced a listing is recorded.

## Implementation
