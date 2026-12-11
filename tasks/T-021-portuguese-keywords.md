# T-021: Widen the Portuguese keywords that pick call pages

**Origin:** [IDEAS.md, 2026-12-11](../IDEAS.md#2026-12-11). Status and area are in [TASKS.md](../TASKS.md).

## Original ask
> what do you think about the keywords we are using to get the listings? Do you think we are being
> exhaustive enough?

> let's go with the portuguese words. I'mokay with having more words and having more trash, because
> it then goes through the extractor

## Repo context
- `INSTITUTION_KEYWORDS` (`collection/sources.py`) decides which links `site_watch` follows on
  company, producer, venue and school sites, and filters a few named sources. Accents are ignored
  since [T-019](T-019-silent-sources-audit.md).
- Of the 85 calls approved or pending review on 2026-12-11, 9 didn't match the list by title or
  address: *chamada aberta*, *performers*, *apoio à circulação*, *apoio à internacionalização*,
  IETM, EFFEA, BOUNCE (*mentoria*) and two *Ginásio de Palhaço* sessions. They arrived only
  because Coffeepaste and Cultura Portugal aren't keyword-filtered.
- English wording (*audition*, *residency*, *call for*) is also missing; the user chose Portuguese
  only for now.

## Proposed approach
1. Draft candidate Portuguese words from the missed calls and common call wording (extras,
   dubbing, funding).
2. Measure each on every company, producer, venue and school homepage: new links it brings in
   beyond the current list, and what they are.
3. Add the words, phrasing the noisy ones; leave out words that bring almost only noise. The
   user accepts more noise, since the extractor filters it.
4. Test real call titles that must match and the measured noise that must not.

## Acceptance criteria
- [x] The added words and the measurement behind them are recorded here.
- [x] A test covers the missed calls and the excluded noise, red on the old list.

## Implementation
- **Measurement (2026-12-11, scratch script, not kept):** 547 homepages, links not already matched:

  | Word | New links | What they were | Decision |
  |---|---|---|---|
  | *programa de apoio*, *apoio à/ao* | 7 | Teatro do Mar's Programa de Apoio à Criação (a real call), ESTC production support, a student office | added |
  | *fundo de / europeu / para* | 1 | IndieLisboa's Fundo de Apoio ao Cinema | added |
  | *oportunidade* | 2 | Jobra's opportunities page, Rede Azul's "Oportunidades a Sul" | added |
  | *chamada* | 9 | Academic calls for papers, play titles ("uma mulher chamada Maria") | added as *chamada aberta / para* |
  | *locução, locutor, voz off, banco de voz, dobragem* | 18 | Dubbing studios' service pages | added |
  | *talento, performer, figuração/figurante, mentoria* | 9 | Crowd's talent sign-up; the rest noise | added |
  | *vaga(s), aula(s)* | 29 | Job openings; ESAD's weekly "Aula Aberta" | added |
  | *internacionalização, treino, precisa-se, jovens criadores, artistas emergentes* | 1 | | added |
  | *circulação* | 17 | All touring dossiers ("Em circulação") | left out |
  | *apoios* | 20 | All sponsor and partner pages | left out |
  | *prémio* | 86 | Award winners' news, every year | left out |

  The added words bring about 70 extra pages on the first run, then only new links. The calls
  behind the left-out words are still caught: *apoio à circulação* by *apoio à*, prize calls by
  *candidatura*.
- **Change:** the words above appended to `INSTITUTION_KEYWORDS`. `KeywordTests` checks 9 call
  titles that must match and 6 noise texts that must not; it fails on the old list.
