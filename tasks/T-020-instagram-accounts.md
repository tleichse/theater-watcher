# T-020: Collect casting posts from chosen Instagram accounts

**Origin:** [IDEAS.md, 2026-12-11](../IDEAS.md#2026-12-11). Status and area are in [TASKS.md](../TASKS.md).

## Original ask
> in the collecting part of the search, are we doing everything we can to ensure we get all the
> new listings from the websites? Is there also a way to get instagram posts, for example from
> "+umcasting", an instagram page in Portugual or from "gepac"? I am afraid that we could not be
> getting all the listings that exist because of policies of webistes or beacuse we are not
> looking close enough or going to the relevant subpages inside the webiste. What do you
> propose?

> let's do 1, 3, 4, and then 2 (i would need to work on a lot for this last one)

This task is proposal 2 of the reply, done last because it needs setup work from the user.

## Repo context
- [T-002](T-002-casting-sources-research.md) decided not to scrape Facebook or Instagram (Meta's
  terms); [GROWTH](../GROWTH.md) notes that most castings live there.
- Meta's Instagram Graph API has a *Business Discovery* query that returns the public posts
  (caption, permalink, timestamp) of another **Business or Creator** account. It needs an
  Instagram professional account linked to a Facebook Page, a Meta developer app, and a
  long-lived token that expires after about 60 days. It can't search hashtags across Instagram or
  read groups.
- Every shared call must name who posted it ([T-006](T-006-traceable-poster.md)): an account that
  reposts others' calls needs the original poster in the caption.

## Open questions
- Which accounts? The exact handle of "+umcasting" and any others the user follows.
- Are those accounts Business or Creator accounts? Business Discovery doesn't work otherwise.
- Do Meta's current access rules still allow this for a personal app without app review? Check
  before building.

## Proposed approach
1. The user creates the Meta app and links an Instagram professional account to a Facebook Page;
   `HOWTO` gets the steps, like the Gmail setup.
2. An `instagram` adapter queries Business Discovery for each configured account and yields one
   listing per post (permalink as URL, caption as text, timestamp as publish date).
3. A command to refresh the long-lived token, and a clear error when it expired.

## Acceptance criteria
- [ ] Posts from the chosen accounts arrive as listings in the weekly collect.
- [ ] Token expiry is reported clearly and refreshable with one command.
- [ ] Tests for the adapter with a recorded API response.

## Implementation
