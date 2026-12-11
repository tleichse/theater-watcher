# T-017: Never lose a Coffeepaste post between collects

**Origin:** [IDEAS.md, 2026-12-11](../IDEAS.md#2026-12-11). Status and area are in [TASKS.md](../TASKS.md).

## Original ask
> in the collecting part of the search, are we doing everything we can to ensure we get all the
> new listings from the websites? Is there also a way to get instagram posts, for example from
> "+umcasting", an instagram page in Portugual or from "gepac"? I am afraid that we could not be
> getting all the listings that exist because of policies of webistes or beacuse we are not
> looking close enough or going to the relevant subpages inside the webiste. What do you
> propose?

> let's do 1, 3, 4, and then 2 (i would need to work on a lot for this last one)

This task is proposal 1 of the reply: collect Coffeepaste often enough, and backfill what was lost.

## Repo context
- A plain HTTP client sees only Coffeepaste's newest ~20 classifieds plus ~10 in a Formação block
  ([GOTCHAS](../GOTCHAS.md#coffeepaste-only-shows-its-newest-20-classifieds-to-a-plain-http-client)).
  On 2026-12-11 the main list covered 12-02 to 12-11, about 9 days.
- Coffeepaste brought 20, 20, 23, 20 and 19 new posts in the collects of 10-18, 10-27, 11-04,
  11-17 and 12-09: each one saw nothing it already knew, so older posts had probably scrolled off.
  `collect` reports nothing about posts it never saw.
- Stored posts by publication day show weekday holes (10-02 to 10-05, 10-27, 12-01, 12-03) where
  Coffeepaste usually has 3 to 8 a day.
- HOWTO already says to collect Coffeepaste alone mid-week, by hand.
- `run_report` rewrites the report of the latest `*-collect.json`, filtered or not.

## Proposed approach
1. A Windows scheduled task runs `collect --source coffeepaste` every day (a few seconds, 2
   pages), catching up after the laptop was off.
2. The adapter raises a `PossibleGap` error, after yielding everything, when a list on the page
   holds nothing already collected; `collect` then shows it in red and in the report's Failed
   table with the date range that may be missing.
3. The full collect's report lists problems from the filtered runs since the previous full run, so
   a gap seen by the scheduled run isn't lost in a report nobody opens.
4. `run_report` targets the latest full run, so a daily Coffeepaste run in between doesn't take
   the extraction numbers.
5. Backfill: page back through the list in a browser to early October, compare the links with
   the database, and collect the missing ones through their detail pages.
6. HOWTO and GOTCHAS updated.

## Acceptance criteria
- [x] A scheduled task collects Coffeepaste daily without anyone running it.
- [x] A collect that may have missed posts says so, in the terminal and in the weekly report.
- [x] `run_report` ignores filtered runs.
- [x] Posts missing since early October are collected and extracted.
- [x] Tests cover the gap error and the report changes.

## Implementation
- **Scheduled task** "theater-watcher Coffeepaste daily" (Windows Task Scheduler, 13:00, starts
  when available, output appended to `data/coffeepaste-daily.log`). Wrapping the command in
  `cmd.exe /c` made every run exit at once with `0xC000013A` (Ctrl+C) before uv started; a
  `powershell.exe -NonInteractive -WindowStyle Hidden` wrapper works. `Out-File -Encoding utf8` is
  needed because PowerShell 5.1 redirection writes UTF-16. Setup steps are in HOWTO.
- **`PossibleGap`** in `collection/adapters/coffeepaste.py`: checked per list in the bundle (the
  main list and the Formação block), raised after every listing was yielded so nothing is lost,
  and only when the source already has listings. It reaches the terminal and the report's Failed
  table through `collect_source`'s existing error handling; no new reporting channel was added.
- **Report:** `latest_run` skips filtered runs; a full run's report adds "Failed in partial runs
  since the last full collect" (blocked-by-filter results left out). Daily runs still write their
  own small reports.
- **Backfill (2026-12-11):** paged back 21 pages (420 links) in Chrome, compared with the 226
  stored URLs. 29 missing posts sat inside the collected period; 16 were published on or after
  2026-09-25 (the first collect) and were added, 13 older ones were left out. The suspected holes
  of 10-02 to 10-05 turned out to be real quiet days. Of the 16, five were castings (a paid fiction
  podcast, a Fever comedy show, a Fátoli micro-series, a Terratreme short, an Imagem Virtual
  fiction) whose deadlines had all passed, so they were skipped at extraction. Extracting them
  together with the day's 11 new posts gave 5 new actions and 2 duplicates.
- Tests: 4 new (gap raised after yielding, no gap when a post is known or nothing is,
  `latest_run` skips partial runs, partial-run failures in the full report); 99 pass.
