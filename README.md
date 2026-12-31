# HSS Job Finder

Job search for graduates in the humanities and social sciences (HSS). The tool collects job postings from many
sites, reads the ads and keeps only the jobs that someone with the respective degree can actually apply for.
The result is published as a web page (in German):

**https://alyxoo.github.io/hss_job_finder/**

## Fields

- **Linguistics and German as a foreign or second language (DaF/DaZ):** teaching, linguistics, technical writing, editing,
  language services, communication and related jobs, in Germany and abroad.
- **Cultural geography:** urban and regional development, mobility, geodata, climate, migration and other jobs
  that a degree in cultural geography qualifies for, with a focus on Berlin.

A switch at the top of the page changes the field.

## What the page offers

- Ranking by fit: every job gets points for how well it matches what you bring (degree subject named in the ad, degree
  level, years of experience, certificates, languages, distance, work permit). The list shows three groups, best matches first, and
  names the reasons for and against each job. The rules are fixed and readable (`page/js/05b-fit.js`), no AI involved
- What an ad demands beyond the degree is named and quoted: vocational training, traineeship, course permits, examiner's licence and
  more. If something is missing that cannot be made up for, the job moves to the last group. What an ad merely wishes for does not count
- What you bring (degree, experience, certificates, languages) is set on the page and decides the order. One tick hides
  the jobs that ask for more
- Four views: all jobs, jobs added since your last visit, your saved jobs and the ones you dismissed, with the reason if you give one
- Filters for place and radius, jobs abroad, area, contract type, home office, good pay and
  entry level. A place can also just move nearby jobs up without hiding the rest
- Notes on what an ad requires (degree, experience, languages, work permit) and warnings about low pay
- Status and notes for saved jobs, saved searches, calendar export of deadlines, CSV export
- PDF export with working links: the top 10 to 100 jobs of the list as it is filtered and sorted, or all saved jobs with status and notes.
  The browser writes the file itself (`page/js/06c-pdf-file.js`, `page/js/06d-pdf-list.js`)
- One layout for wide screens, small windows and phones
- Everything you set or save stays in your own browser. Nothing is stored on a server.

## How it works

GitHub Actions runs the search twice a day (`.github/workflows/hss_job_finder.yml`). Each run

1. collects postings from job portals, employer pages and feeds (`hss_job_finder/sources`, `config.yaml`) and from the
   career pages of about 800 employers (`career_pages.yaml`): providers of integration courses, language schools,
   universities, institutes and publishers in Germany, its neighbours and Scandinavia. Lists that only appear in a browser are
   read with the Chrome that GitHub's machines already have,
2. reads the ads, including the real one behind a short notice, and extracts requirements, pay and deadlines (`details.py`,
   `facts.py`, `requirements.py`, `qualifications.py`, `experience.py`). Each sentence and list item is judged on its own
   (`clauses.py`), so a wish does not turn its neighbour into one,
3. sorts out jobs that do not fit the degree or need a work permit the employer will hardly arrange (`filters/`,
   `rules.py`), and notes which degree an ad asks for (`filters/degrees.py`),
4. builds the page (`report.py`, `page/`) and publishes it with GitHub Pages.

What has already been read is kept in the `data` branch, so later runs only read new ads. After a change to what is read, raise
`CACHE_VERSION` in `details.py`: the next runs read the known ads once more, new ones first.

## Fetching

On GitHub the tool gives its name with every request. It waits between requests to the same site. When a site shows a bot check or refuses
access, the tool stops reading that site and does not try to get around it. A list that spans several pages is followed as far as
robots.txt allows (`robots.py`).

## Local script

Some sites cannot be reached from GitHub. The owner of the repository reads them with `fetch_jobs.sh` on a
local computer, and the script uploads the results to the `data` branch. The next run on GitHub includes them.

```
./fetch_jobs.sh                  # start by hand, asks which sources to read, t in this menu sets up the daily start
./fetch_jobs.sh --daily 12:30    # from now on every day at this time (Linux with systemd)
./fetch_jobs.sh --daily off      # stop the daily start
```

The script updates itself from GitHub at start and sets up its own Python environment. It opens the installed Chrome
with a profile of its own, reads one page after the other with pauses, leaves out images and fonts, and stops at a
fixed number of pages per site. The next run continues with the rest. It also reads the sites that the last run on
GitHub could not reach.

## Development

```
pip install -e ".[test,browser,abroad]"
pytest
```

All search terms, sources and limits are in `config.yaml`. The career page of a single employer is one line in
`career_pages.yaml`. Jobs found by hand, for example standing calls without single ads, go into `manual_jobs.yaml`.
The filters for each area are in `hss_job_finder/filters/`.

The log of every run ends with the state of the sources: which ones did not answer, why and since when, and which ones
answer but have been empty for a while.

Before a new source goes in, `python -m hss_job_finder.check_pages URL` shows what the tool sees on a page, and
`--sources "part of the name"` lists the jobs that an entry in `config.yaml` or `career_pages.yaml` finds, with `--final`
also those that remain after all ads are read. `--browser` reads in Chrome like `fetch_jobs.sh`. The workflow "Seiten prüfen" does the same on
GitHub, where some sites answer differently than at home.

## Using it for another degree

1. Fork the repository.
2. Under Settings > Pages, set the source to GitHub Actions.
3. Change the areas, search terms and sources in `config.yaml` and add filters for your field in
   `hss_job_finder/filters/`.

## License

MIT. The two fonts in `hss_job_finder/page/fonts` are under the SIL Open Font License, see `OFL.txt` there.
