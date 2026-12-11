# Changelog

What shipped, newest first.

<!-- Format: one `##` heading per release: `## YYYY-MM-DD` until the project has version numbers, then
`## vX.Y.Z (YYYY-MM-DD)`. Under each release, `###` subsections by kind: Features / Fixes /
Enhancements / Ops. Write one bullet per shipped change, starting with `[area]` and describing
the result a user sees, not internal reasoning. Add the bullet in the same change that flips
the task to `done`. -->

## 2026-12-11

### Features
- [collection] Calls listed on the Ministry of Culture's portal (Cultura Portugal › Apoios) are
  collected, including GEPAC's funding notices.

### Enhancements
- [collection] Sites whose menus are built in JavaScript are now read through their sitemaps, so
  new course and call pages on them are found.
- [collection] Company, producer, venue and school sites are searched with more Portuguese call
  wording (*chamada aberta*, *programa de apoio*, *figurantes*, *locução*, *mentoria* and others),
  so funding calls, extras castings and voice castings worded that way are found.

### Fixes
- [collection] Call pages whose address has no accents ("inscricoes", "audicoes") are now found,
  and sites that moved to a new address are read where they now live. Curtas Vila do Conde's
  calls are collected from its festival site, and 11 dead or hijacked sites are no longer visited.
- [collection] Coffeepaste is collected every day by a scheduled task, so posts no longer scroll
  off its 20-post list unseen; a collect that may have missed posts now says so, and the weekly
  report lists gaps found by the daily runs. 16 missed posts since late September were recovered.

## 2026-10-08

### Enhancements
- [collection] Far more sources now yield listings: company, venue and school sites are read
  through their feed and homepage together, plus up to three sections likely to hold calls
  (auditions, training, news). Sources that ever produced a listing went from 175 to 251.
- [collection] Visões Úteis is collected from its news page; EPTC Cascais from its posts.

### Features
- [collection] Every `collect` writes a report to `data/digests/reports/` (sources visited,
  reached, blocked, failed, pages fetched, new content by group), flags partial runs, and
  `run_report` adds what extraction made of it.

### Fixes
- [collection] Calls hidden behind image links, in addresses, or behind redirecting homepages are
  no longer missed; one broken or robots-refused page no longer stops a whole site.
- [collection] Moved, parked and duplicate websites corrected in the contact lists.

## 2026-10-01

### Docs
- [research] Final source list for the digest: castings (Coffeepaste, enCAST, TNSJ, TNDM,
  São Luiz, Plural), production news (Plural, the Film Commission, TV news), funding
  (DGArtes, Fundação GDA), and training (ACT, Vocare, Coffeepaste). Only sources that name
  who posts are used.

### Fixes
- [digest] The email footer no longer lists every source; it says the opportunities are
  gathered by the relATOR team.
- [collection] Wider keyword pre-filter on TNSJ, TNDM, and the TV news feeds, so calls worded
  differently ("Procuram-se intérpretes…", "Recrutamento…", "Concurso…") still reach
  extraction.

### Features
- [collection] A contacts database of everyone in Portugal who posts castings, auditions, training
  or funding: 880 organisations (theatre companies, film and TV producers, casting companies and
  agencies, dubbing studios, the Rede de Teatros e Cineteatros and other venues, festivals,
  schools, funders and film commissions), each with its type and region, filterable under
  *Organizações* in the admin. About 590 of their websites are now watched for new calls.
- [digest] `build_digest` renders the weekly issue as an email-ready HTML page plus a
  plain-text version, in pt-PT: Últimos dias, the five pillars, Formação, Apoios, No radar,
  and Candidaturas permanentes, with Novo, pillar, and region badges and deadline chips.
- [collection] Collected listings become draft opportunities through the `/extract` command in
  Claude Code: pt-PT titles and summaries, the poster, region, dates and pay, with duplicates
  across sources merged and out-of-scope items skipped with a reason.
- [collection] Listings are collected from all 16 sources (castings, TV and film production
  news, funding calls, and training) with one `collect` command. It respects each site's
  robots.txt and crawl delay.
- [backend] Every opportunity in the digest names who posted it: the admin refuses to approve
  an action without one, and a "Sem quem publica" filter lists the ones still missing it.
- [backend] Opportunities can be stored and reviewed in the admin: sources, organisations,
  and actions, each tagged with a region (Norte, Centro, Sul, Ilhas, Nacional), plus filters,
  bulk approve and reject, and a flag for actions that would close before the next issue.

### Ops
- [repo] The project now runs locally: a Django app (one app each for catalogue, collection,
  and digest) with SQLite, settings in `.env`, and the admin in European Portuguese.

## 2026-09-30

### Docs
- [architecture] Defined how the digest works: an "actions" data model with sharing history
  and deadlines; rules for which actions are open, new, or closing soon; the email layout
  (Últimos dias, the five pillars, Formação, Apoios, No radar, permanent calls); and a local,
  zero-cost stack (Django + SQLite, extraction through Claude Code, and sending through Gmail).

### Ops
- [repo] Set up the project's documentation system: README map, working agreement
  (`CLAUDE.md`), pitfalls log, ideas inbox, task index with a per-task template, and this
  changelog.
