# Gotchas

Pitfalls we've already hit, so we don't rediscover them. Check the topic you're about to touch.

<!-- Format: entries are grouped under a `##` heading per topic (area of code or kind of problem),
not by date. Each entry is a `###` heading with a symptom-style title, then what goes wrong
and why, then a **Fix:** line. Where a mistake happened again, add a **Recurred:** line naming
each date and task. Entries are only added or amended, never deleted. If one stops applying,
add **Obsolete since YYYY-MM-DD:** with the reason. -->

## Sources & research

### Search results point to source pages that no longer exist
Search engines kept showing `tndm.pt/pt/audicao/` and `tndm.pt/pt/` after TNDM relaunched its
site, and both now return 404. People Stars' `/castings` page looks active, but its newest call
closed in 2024. A catalogue built only from search results, or from summaries of pages
nobody opened, will list dead or stale sources. Found in
[T-002](tasks/T-002-casting-sources-research.md).
**Fix:** before adding a source to the catalogue, load it directly with `curl`, check the HTTP
status, and check the date of the newest listing.

### A 200 on `/feed/` doesn't mean the site has a feed
Conservatório Vocare returns HTTP 200 for `/feed/`, but the body is its "Página não
encontrada" page. EVOÉ's `/feed/` is a real RSS feed, but it lists comedy shows, not the
courses we wanted. Checking only the status code would have recorded both as usable feeds.
Found while checking training sources in [T-002](tasks/T-002-casting-sources-research.md).
**Fix:** open the feed and confirm it's XML with `<item>`/`<pubDate>` entries of the kind
you want and recent dates.
**Recurred:** 2026-10-01, [T-007](tasks/T-007-collectors.md). Feeds that T-002 recorded as live
turned out dead when the collectors were built: São Luiz's `/feed/` has one post from 2018,
Zapping's casting tag stops in 2018, and the Film Commission's feed is valid XML with zero
items. Check freshness again when building the collector, not just during research.

### Coffeepaste only shows its newest ~20 classifieds to a plain HTTP client
The listing page renders about 20 classifieds (plus about 10 in a Formação block). `?page=2`
is ignored, `sitemap.xml` doesn't include current posts, and the "next page" button calls a
private CMS endpoint (`repeater.bondlayer.com/fetch`) that rejects a hand-built request with
"invalid project or collection". Found while building the collector in
[T-007](tasks/T-007-collectors.md).
**Fix:** read the page's content bundle (`cdn.bndlyr.com/…/_p/content.*.js`), which holds
those items as structured JSON, and collect often enough that no more than about 20 posts
appear between runs (about every 5 days at current volume).
**Recurred:** 2026-10-27, Monday routine. Runs on 10-18 and 10-27 (9 days apart) left posts from
10-16 to 10-20 uncollected, including an NPS casting call, and an earlier gap had lost posts from
10-12. Nobody noticed, because `collect` reports nothing about posts it never saw. To backfill:
in a real browser the list's "PROXIMO" button does page back (5 pages ≈ 100 posts); copy the
`/classificado/` links, then pass each missing URL to the coffeepaste adapter as `list_url`.
Every detail page carries its own item in the same content bundle. `latest.xml` exists but is
empty.
**Recurred:** 2026-12-11, [T-017](tasks/T-017-coffeepaste-no-gaps.md). Paging back through 21
pages found 16 posts from since 2026-09-25 that were never collected (gaps on 09-25, 10-28/29,
11-09 and 11-30), five of them castings that had closed by then. Now a scheduled task collects
Coffeepaste daily, and the adapter fails with `PossibleGap` when none of the listed posts is known.
To backfill, in the browser collect the `/classificado/` links while clicking
`.bl-pagination-next` (20 per page; a script in the page can loop it), compare them with the
stored URLs, and pass each missing one to the adapter as `list_url`; keep only the item whose URL
matches, since a detail page's bundle also lists other posts.

### Some company sites look dead from the work network but aren't
On the work network, a few theatre company sites (Escola de Mulheres, Teatro das Beiras,
Projecto Ruínas, Astro Fingido) fail with `SSLError: self-signed certificate in certificate
chain` over HTTPS, or with a 403 titled "Access Notification" (`Server: Cato`) over HTTP. That's
the corporate web filter blocking the site by category, not the site being down. WebFetch goes
through the same filter, so it fails too. Earlier site checks in
[T-013](tasks/T-013-producer-and-company-sources.md) treated these as dead and left the
websites blank; the DGArtes directory crawl showed they were live.
**Fix:** check a suspect site with a web search (the result pages show it's indexed and
current) instead of loading it. Keep it in `companies.csv`: those sources fail from the work
network and collect normally from any other. Don't try to get around the filter.
**Recurred:** 2026-10-01, T-013: the full `collect` showed about 25 of these in red, which
looked like breakage. `collect` now recognises the filter (a self-signed certificate, or
`Server: Cato`) and groups those sites in one line at the end.

### Accents come out as "Ã§" and "Ã£" on some sites
JAT (`colectivojat.com`) and A Oficina (`aoficina.pt`) send `Content-Type: text/html` with no
charset, and declare UTF-8 only in a `<meta>` tag. With no charset in the header, `requests`
falls back to ISO-8859-1, so "Formação" was stored as "FormaÃ§Ã£o". Found during the first
`/extract` over the new company sources in
[T-013](tasks/T-013-producer-and-company-sources.md).
**Fix:** `Fetcher.get` decodes as UTF-8 when the header has no charset and the bytes are valid
UTF-8. The four listings already stored were repaired in place, so they weren't queued for
extraction again. To look for this, search for "Ã§" or "Ã£", not a bare "Ã", which is a real
letter ("NÃO").

### A source removed from the registry keeps failing every collect
`sync_sources` creates and updates a `Source` row for each entry in `collection/sources.py` and
each CSV row with a website, but it never touched rows that had dropped out. After eight producer
websites were blanked in `producers.csv` (unreachable, robots.txt, or not useful), their sources
stayed active, and `collect` would have reported each one as "not in collection/sources.py" every
week. Found after the first producer collect in
[T-013](tasks/T-013-producer-and-company-sources.md).
**Fix:** `sync_sources` now deactivates every source that isn't configured any more. Listings it
already collected stay in the database; mark the unextracted ones as skipped if they aren't
wanted.
**Recurred:** 2026-10-01, [T-015](tasks/T-015-exhaustive-contacts.md), for organisations: a row
removed from a CSV stays in the database as an `Organisation`. Sync can't delete it, because past
actions may point to it. After removing rows, delete the leftover organisations by hand if no
action uses them.

### Merging contact lists by website joins organisations that share a site
Many organisations don't have a site of their own: a school's theatre has a page on the school's
site, a festival lives on its company's site, a venue's page is on the town council's site, an
agent's "website" is the agency's roster page. Matching candidates to existing rows by website
merged ESMAE into Teatro Helena Sá e Costa, and let an agent's row claim Klip's site so the agency
itself ended up uncollected. Directories also file organisations under the wrong type: Cineguia
lists Fantasporto as an "Individual", so a rule that dropped individuals dropped a major festival.
Found while building the contacts database in [T-015](tasks/T-015-exhaustive-contacts.md).
**Fix:** match by name first, and by website only within the same file. When two organisations
share a host, keep both and set `collect` to `no` on the one that isn't the site's owner. After a
merge, read the skip list for big names before trusting a rule.

### A site with a feed looked silent because the feed was empty
`site_watch` used to read only the feed when a homepage advertised one. WordPress advertises
`/feed/` even when the site never posts, so 97 sites with an empty or years-old feed were never
read past it, while 36 of their homepages linked a current matching page. Found in
[T-016](tasks/T-016-silent-sources.md), auditing the 413 sources that had never collected anything.
**Fix:** `site_watch` reads the feed and the homepage links (and a few sections), skipping
addresses already collected. A feed is a bonus, never a replacement for the page.

### Only the first link to a page was checked for keywords
A card links the same page several times: an image (no text), the title, then "Ler mais".
`site_watch` and `html_list` kept the text of the first anchor only, which was empty, so
Visões Úteis's "Estão abertas as inscrições…" never matched. Found in
[T-016](tasks/T-016-silent-sources.md).
**Fix:** match against every anchor text of a link, and against its address.

### A keyword stem matches inside unrelated words
`INSTITUTION_KEYWORDS` uses stems (`curso`, `audiç`) so one pattern catches plurals and
inflections. A stem also matches inside other words: `curso` matched "Re**curso**s Humanos", which
almost every institution links, and filled extraction with ESMAE staff pages. Matching the whole
address had the same effect (every page under Jobra's `/cursos-…-inscricoes-abertas/` matched).
Found extracting the first big collect in [T-016](tasks/T-016-silent-sources.md).
**Fix:** anchor a stem that is also a common word ending with `\b` (`\bcurso`), and match only
the last segment of an address. Check a new stem against "Recursos", "concurso" and similar
before adding it.
**Recurred:** 2026-12-11, [T-018](tasks/T-018-javascript-sites.md): `atriz` matched
`9-beatriz-pereira`, a performer's page in Teatro do Frio's sitemap, once sitemaps were read. `ator`,
`atriz`, `actor` and `actriz` are now anchored with `\b` too.
**Recurred:** 2026-12-11, [T-019](tasks/T-019-silent-sources-audit.md): `formaç` matched
"In**formaç**ões" (Theatro Circo's only listing was its *Informações* page), and once accents were
ignored, `seleç` matched "filmes **selec**ionados" on festival sites. Now `\bformaç` and `seleção`.

### Addresses carry no accents, so accented keywords missed them
Keywords are written with accents (`inscriç`, `audiç`, `formaç`) and were matched as written, but
addresses drop them: Curtas's news cards are image links with no text, and their address
(`…-abre-inscricoes-para-a-35a-edicao/`) never matched `inscriç`. ACT's 2027 multicamera course,
Voices Media's `/audicoes-de-voz` and Monstra's `/inscricoes/` were missed the same way when the
link text didn't match. Found in [T-019](tasks/T-019-silent-sources-audit.md).
**Fix:** `matches` folds accents on both sides before matching, so write keywords with accents as
before; check a new stem against its unaccented form too ("informacoes").

### A source's homepage moved to another host and every link was dropped
`site_watch` keeps only links on the source's own host. When the homepage redirects elsewhere
(`www.fimp.pt` → `2026.fimp.pt`, `fest.pt` → `site.fest.pt`, Loop Audiovisual to `loopstudio.pt`),
every link was judged against the old host and dropped. A portal is the same problem without a
redirect: `www.curtas.pt` only links to `festival.curtas.pt` and other subdomains. Found in
[T-019](tasks/T-019-silent-sources-audit.md).
**Fix:** `site_watch` reads the site where the redirect landed (`Fetcher.last_url`). A portal gets
the real site as its address in the CSV. A redirect can also mean the domain changed hands:
Teatro Nacional 21's now lands on a casino, so check where a moved site lands before trusting it.

### GEPAC's site refuses automated clients
`gepac.gov.pt` is a Nuxt app whose content comes from a CMS API, but CloudFront answers a
non-browser client with a 403 "Request blocked", robots.txt included, and the API returns 404 to a
plain request. Found while looking for an API behind JavaScript-built sites in
[T-018](tasks/T-018-javascript-sites.md).
**Fix:** don't work around the block (no faked browser headers). GEPAC's notices are also listed on
Cultura Portugal's *Criar › Apoios* page, collected as `cultura-portugal`.

## Extraction

### A feed's publish date can be years older than the offer
ACT Escola de Actores reuses the same post for each new edition of a workshop, so its RSS
`pubDate` is from 2024 even when the page lists October 2026 dates (or "Datas a anunciar").
Under the 30-day rule ([T-003](tasks/T-003-digest-architecture.md) step 1), an action with no
deadline or event date but an old `published_at` expires on import and never reaches the
digest. Found during the first extraction ([T-008](tasks/T-008-extraction.md)).
**Fix:** take dates from the page text, not the feed. A workshop with no dates at all is
skipped ("dates to be announced") instead of imported with a stale publish date.

## Review

### A placeholder organisation gets an anonymous action past the poster rule
An action can't be approved without an `organisation` ([T-006](tasks/T-006-traceable-poster.md)).
On 2026-10-01 an organisation named "Sem organização" was created in the admin and set on an
enCAST call that only said "Associação Cultural", so it was approved and went out in issue #2
with no traceable poster. Found on 2026-10-08 while checking the sources database
([T-016](tasks/T-016-silent-sources.md)).
**Fix:** when a listing doesn't name who posts it, reject the action; don't create a stand-in
organisation. The action was set to *Rejeitada* and the placeholder deleted.

## Django

### Django 6.1 configures email with `MAILERS`, not `EMAIL_*`
`startproject` on Django 6.1 generates a `MAILERS` setting. SMTP settings go in its
`OPTIONS` (`host`, `port`, `username`, `password`, `use_tls`), not in the `EMAIL_HOST`,
`EMAIL_HOST_USER`, ... settings that most guides and older code still use. Those are
deprecated and go away in Django 7.0. Found while connecting Gmail in
[T-010](tasks/T-010-send-and-weekly-run.md).
**Fix:** configure `MAILERS['default']` as in `config/settings.py`. In tests Django swaps
every mailer for the in-memory one, so tests never send real email.

### Django 6.1 has no way to embed an image in an email
The old trick (`message.mixed_subtype = 'related'` plus a `MIMEImage` attachment) now raises
`AttributeError: EmailMessage no longer supports the undocumented mixed_subtype attribute`.
Attaching a `MIMEPart` puts it in a `multipart/mixed` wrapper, where mail clients show it as an
attachment rather than inline. Found while adding the logo to the email header in
[T-010](tasks/T-010-send-and-weekly-run.md).
**Fix:** `DigestEmail` in `digest/send.py` overrides `message()` and calls
`msg.get_body(('html',)).add_related(...)` with a `Content-ID`, which gives the correct
`multipart/alternative › multipart/related › [html, image]` structure. The template links to it
with `cid:logo`, and `build_digest`'s browser preview swaps that for the file on disk.

## Email delivery

### The work network blocks sending email (SMTP)
On the user's work laptop and network, `send_digest` failed with `SMTPServerDisconnected:
Connection unexpectedly closed: [WinError 10054]` before Gmail even greeted. Probing
`smtp.gmail.com` showed ports 587 and 25 reset immediately, and port 465 answering with a
**self-signed certificate in the chain** (a firewall intercepting the traffic, not Gmail).
HTTPS (443) works, which is why collection and Gmail in the browser are fine. Credentials
were never reached, so this isn't a password problem. Found on the first real send in
[T-010](tasks/T-010-send-and-weekly-run.md).
**Fix:** sending now goes through the Gmail API over HTTPS (`digest/gmail.py`), which this
network allows with valid certificates. If you ever go back to SMTP, use a network that allows
it (home Wi-Fi, a phone hotspot). Don't try to get around the firewall's certificate: that
inspection is the network owner's policy.

### Gmail API logins expire every 7 days while the app is in "Testing"
`gmail.send` is a "sensitive" scope. An OAuth app left in **Testing** with an **External**
audience gets its refresh token revoked after exactly 7 days, so a weekly digest would need a
new browser login almost every week. Found while planning the Gmail API switch in
[T-010](tasks/T-010-send-and-weekly-run.md).
**Fix:** publish the app (Audience › **Publish app**, "In production") without submitting it
for verification. That's fine for personal use, at the cost of a one-time "unverified app"
warning. If it ever expires anyway, `send_digest` says to run `authorize_gmail`.
**Recurred:** 2026-10-01, [T-010](tasks/T-010-send-and-weekly-run.md). Publishing turned out to
be blocked. "In production" needs a homepage and a privacy policy URL on a domain **you've
proven you own**, and `https://github.com/<user>/<repo>` was rejected ("not registered to
you"). Without your own verified site (GitHub Pages verified in Search Console, or a paid
domain), the practical fix is to stay in **Testing**, add your address under **Test users**,
and accept a new login roughly every week.

## Repository & paths

### Project name is spelled two ways
The GitHub repo and this folder are `theater-watcher` (American spelling), but the local parent
folder is `theatre-watcher` (British spelling). If you type a path from memory, you'll get one of
them wrong. Found while bootstrapping the repo ([T-001](tasks/T-001-bootstrap-doc-system.md)).
**Fix:** use `theater-watcher` everywhere inside the project, in code, docs, and package names.
Copy absolute paths from the environment instead of retyping them.
