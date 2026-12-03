# target-market-heat-map

Pick a target market and get a heat map and two ranked lists, one of US and one of Canadian metro areas, showing where that market is densest, from public counts, with your own account list on top.

![Example map: public counts of software and IT firms by metro area, with 26 invented accounts](docs/map-example.png)

The picture is the example page in `examples/`. The glow and the ranked lists are public government counts. The pins are 26 invented accounts.

## Why it exists

Territory planning starts with one question: where are the companies we sell to? The CRM shows the accounts you already know. It does not show how many companies of your target market a region has.

Governments count them. The US Census Bureau and Statistics Canada publish the number of businesses in each industry for every metro area. Other agencies publish lists of hospitals and colleges. This tool reads those files, ranks the metro areas, and puts your accounts on the same map. You can then see where to put field sales, which regions to target with ads or outreach, and where your list is thin.

A metro area with a high public count and few of your accounts is a gap in your list. It is not a small market.

## The five presets

Each preset is one small settings file in `presets/`. It names the public source for the US and for Canada, which rows count, and how each row maps to a metro area.

| Industry | Public source | What is counted | Licence | As of |
|---|---|---|---|---|
| Software and IT services | US: [Census County Business Patterns 2023](https://www.census.gov/data/datasets/2023/econ/cbp/2023-cbp.html), read 2026-11-11. Canada: [Statistics Canada, Canadian Business Counts, June 2026, table 33-10-1176-01](https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=3310117601), read 2026-11-11 | Businesses with employees in NAICS 5415 (computer systems design and related services) and software publishers (5112 in the US file, 5132 in the Canadian file) | US: [open data](https://www.census.gov/about/policies/open-gov/open-data.html). Canada: [Statistics Canada Open Licence](https://www.statcan.gc.ca/en/terms-conditions/open-licence) | US 2023. Canada June 2026 |
| Hospitals and health systems | US: [CMS Provider of Services file, Q3 2026](https://data.cms.gov/provider-characteristics/hospitals-and-other-facilities/provider-of-services-file-quality-improvement-and-evaluation-system), read 2026-11-11. Canada: [Statistics Canada, Canadian Business Counts, June 2026](https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=3310117601), read 2026-11-11 | US: hospitals (provider category 01, every subtype) that the file lists as active providers, counted by metro area and drawn at their county's point. Canada: hospital locations with employees (NAICS 622) | US: [public domain, US Government work](https://data.cms.gov/sites/default/files/2026-09/e5bb2f9f-313c-4943-8705-69bc21b8ec42/api-faq-1-7.txt). Canada: [Statistics Canada Open Licence](https://www.statcan.gc.ca/en/terms-conditions/open-licence) | US July to September 2026. Canada June 2026 |
| Colleges and universities | US: [NCES IPEDS directory file HD2024](https://nces.ed.gov/ipeds/help/complete-data-files), read 2026-11-11. Canada: [Statistics Canada, Canadian Business Counts, June 2026](https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=3310117601), read 2026-11-11 | US: active, degree-granting institutions, at the coordinates IPEDS gives. Canada: community college, CEGEP and university locations with employees (NAICS 6112, 6113) | US: [public domain, NCES statement](https://nces.ed.gov/about/public-access-research). Canada: [Statistics Canada Open Licence](https://www.statcan.gc.ca/en/terms-conditions/open-licence) | US HD2024, file dated 2025-09-21. Canada June 2026 |
| Banks and credit unions | US: [Census County Business Patterns 2023](https://www.census.gov/data/datasets/2023/econ/cbp/2023-cbp.html), read 2026-11-11. Canada: [Statistics Canada, Canadian Business Counts, June 2026](https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=3310117601), read 2026-11-11 | Businesses with employees in NAICS 5221: banks, savings institutions and credit unions. Each branch counts | US: [open data](https://www.census.gov/about/policies/open-gov/open-data.html). Canada: [Statistics Canada Open Licence](https://www.statcan.gc.ca/en/terms-conditions/open-licence) | US 2023. Canada June 2026 |
| Fintech and financial services | US: [Census County Business Patterns 2023](https://www.census.gov/data/datasets/2023/econ/cbp/2023-cbp.html), read 2026-11-11. Canada: [Statistics Canada, Canadian Business Counts, June 2026](https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=3310117601), read 2026-11-11 | Businesses with employees in NAICS 5222 (lenders that take no deposits), 5223 (loan brokers, payment processing and clearing) and 5239 (portfolio management, investment advice and other investment activity) | US: [open data](https://www.census.gov/about/policies/open-gov/open-data.html). Canada: [Statistics Canada Open Licence](https://www.statcan.gc.ca/en/terms-conditions/open-licence) | US 2023. Canada June 2026 |

Every preset has a Canadian count. Metro areas are placed with the [Census 2026 Gazetteer Files](https://www.census.gov/geographies/reference-files/time-series/geo/gazetteer-files.html) (read 2026-11-11) in the US and the [Canadian Geographical Names Database](https://open.canada.ca/data/en/dataset/e27c6eba-3c5d-4051-9db2-082dc6411c2c) (Open Government Licence - Canada, read 2026-11-11) in Canada. No geocoding service is called.

Why these fintech codes: NAICS has no fintech code. Fintech firms that lend without taking deposits sit in 5222, payment processors and loan brokers in 5223, and investment platforms and advisers in 5239. Banks and credit unions (5221) have their own preset. Securities dealers, brokers and exchanges (5231, 5232) are left out. A fintech firm the agencies class as a software publisher is in the software preset instead. The code lists were read on Statistics Canada's NAICS 2022 pages on 2026-11-11.

Why the banks preset uses business counts: branch-level files exist (FDIC BankFind for banks, NCUA call report data for credit unions), but when they were read on 2026-11-11 neither the FDIC BankFind API page, the FDIC website policies page nor the NCUA data page stated reuse terms. The NCUA branch file also has no coordinates. So this repo does not ship them. The Census count covers credit unions as well as banks. The preset format can read a branch file with coordinates (see "Add your own preset").

## How it works

1. A preset names its files. For each file it says which rows count (for example NAICS 5415, or "active hospitals only"), which column holds the count, and which column holds the metro area code. A file that lists one institution per row, like IPEDS, counts each row once.
2. Each row is placed in a metro area by its code: a Census metro area code in the US, a Statistics Canada census metropolitan area (CMA) code in Canada.
3. Each count is drawn on the map at one point. A US metro area or county is drawn at its Census internal point. A CMA is drawn at the point of its first-named town in the Canadian Geographical Names Database. A college is drawn at its own coordinates.
4. Your accounts are placed at their coordinates, or at their town's point from the same public files.
5. Each country's metro areas are ranked by that country's public count. Next to each: how many of your accounts are within 50 km of its point. Ties go to the area with more of your accounts, then to the name.
6. Every row that does not land in a metro area is still listed, with the reason: no metro code, a code the preset marks as outside any metro area, or a code the place file does not know.

The United States and Canada are always ranked apart, in two lists. The US numbers and the Canadian numbers come from different agencies that count in different ways and in different years, so a US count and a Canadian count are not comparable. Each list's heading names its source, its year and what it counts. The glow is split the same way: each country's glow is scaled to that country's own counts, so neither country looks denser because of how it is counted. Compare metro areas within a country, never across the border.

## Install and use

Python 3 with the standard library only. Tested on Python 3.13 on Windows.

```
git clone <this repo>
cd target-market-heat-map
python build_map.py --list
```

Build one page per preset from the small extracts in `data/`:

```
python build_map.py --preset software-it --accounts examples/accounts-example.csv
python build_map.py --preset hospitals --accounts examples/accounts-example.csv
python build_map.py --preset colleges --accounts examples/accounts-example.csv
python build_map.py --preset banks --accounts examples/accounts-example.csv
python build_map.py --preset fintech --accounts examples/accounts-example.csv
```

Each command writes `out/<preset>.html`. Serve the folder and open the page:

```
python -m http.server 8000
```

Then open `http://localhost:8000/out/software-it.html`. The ready-made example is at `http://localhost:8000/examples/software-it-example.html`.

Serve the page rather than opening the file directly. The OpenStreetMap tile policy says browsers are expected to send a valid Referer header ([tile usage policy](https://operations.osmfoundation.org/policies/tiles/), read 2026-11-11). To use another tile provider, pass `--tiles` with its tile address and `--tiles-attribution` with the credit line it asks for.

Print the ranked lists instead of a page, or save them as a CSV:

```
python rank.py --preset fintech --accounts my-accounts.csv --top 25
python rank.py --preset banks --csv out/banks-ranked.csv
```

### Use the full public files

The extracts in `data/` hold only part of each file (see "Limits"). For a real plan, download the full files once and point the build at them:

```
python fetch_public_data.py --preset software-it --download
python build_map.py --preset software-it --data data/full --accounts my-accounts.csv
```

Without `--download`, `fetch_public_data.py` only lists what it would fetch. It writes `data/full/SOURCES.json` with each address and the date it was read.

### Your own account list

A CSV with these columns. Only `id`, `company`, `city` and `region` are needed.

```
id,company,domain,segment,city,region,lat,lon,note
a-1,Example Company A,company-a.example,customer,Austin,TX,,,
a-2,Example Company B,company-b.example,prospect,Waterloo,ON,,,
a-3,Example Company C,company-c.example,prospect,Exampletown,XX,45.0,-75.0,any region works when lat and lon are given
```

`region` is a two-letter US state code or Canadian province code. `segment` colours the pins (for example customer and prospect). An account with `lat` and `lon` is placed there. Without them, the town is looked up in the Census place file or the Canadian names database. With the small extracts, only the example towns are in those files: run `fetch_public_data.py` first, or give coordinates. An account that cannot be placed is listed by name with the reason.

The example list in `examples/accounts-example.csv` is invented. Its domains end in `.example`, a name reserved for examples.

### Add your own preset

Copy a file in `presets/` and change it. No code changes. The build finds every `.json` file in `presets/`, and `--preset` also takes a path. The main fields of each source:

| Field | What it holds |
|---|---|
| `dataset`, `page`, `download`, `read`, `as_of`, `licence`, `licence_url` | Where the file comes from, the date you read it, and its terms. The page prints them |
| `file`, `extract` | The data file's name, and the path of a small extract to use when no `--data` folder is given |
| `filters` | Which rows count: a column and a list of values (`in`) or a pattern (`regex`) |
| `count` | The column that holds the count. Leave it out when each row is one business or institution |
| `area` | The column with the metro area code, and the place file to look it up in (`us-metros` or `ca-names`) |
| `point` | Optional: the latitude and longitude columns, or the state and county code columns, when rows carry their own place |
| `rank_group`, `unit` | The heading of the list a source is ranked in. Sources with the same group share one list, so they must count the same thing in the same country. A group that mixes countries is refused |

For a NAICS code that the presets do not use, copy `fintech.json`, change the codes in its two `filters`, and run with `--data data/full`.

Run the tests from the repo folder:

```
python -m unittest discover -s tests -t .
```

The tests never reach the network and never start a process. A guard blocks both while they run, and four tests prove it fires. A hand-made preset in `tests/fixtures` proves that a new preset, with its own place file, runs through every script with no code change.

## What the page shows

- Two glows, one for the US counts and one for the Canadian counts, each on its own scale, and a pin for each of your accounts, coloured by segment.
- Two ranked lists, "United States" and "Canada", each from its own source, with your accounts within 50 km of each metro point.
- "Clusters in your list": places where at least three of your accounts sit within 15 km.
- Click a metro area or a pin to see the public counts and your accounts nearby, at 15, 50 or 100 km.
- A box that lists every row and account with no metro area or no point, and a Sources box with each file's address, the date it was read, and its licence.
- Buttons to download the ranked lists and your placed accounts as CSV.

All the data is inside the HTML file. The page loads Leaflet 1.9.4 from cdnjs.cloudflare.com, leaflet.heat 0.2.0 from unpkg.com, and the map tiles. With no internet the lists still work, and the map shows a short message instead.

## Limits

- Public counts say how many businesses an area has, not where they are or who they are. Each count is drawn at one point for the whole metro area.
- The two countries are not counted the same way. Census County Business Patterns counts establishments with paid employees in 2023. Statistics Canada counts business locations with employees in June 2026. That is why they are ranked in two lists and glow on two scales. A Toronto number and a New York number cannot be compared.
- The 2023 Census file uses the 2017 NAICS codes, so software publishers are 5112 there and 5132 in the Canadian file. The 2023 file holds 5112 rows and no 5132 rows.
- The extracts in `data/` are small on purpose. Census rows cover the 150 (software), 200 (banks) or 100 (fintech) metro areas with the most establishments. Hospitals are Colorado only, and colleges are North Carolina only. The Canadian extracts hold every CMA. So the example rankings rank within that part. Use `--data` with the full files for a full ranking. Each preset's `extract_note` says how its extract was cut.
- In Canada only census metropolitan areas are counted. Places outside a CMA are not.
- US hospitals whose CMS metro code starts with 999 are counted as outside any metro area. In the Colorado extract those are exactly the 80 rows the file flags as rural, 42 of them active. Colleges with a negative IPEDS metro code are counted the same way. Both are still drawn on the map.
- Accounts without coordinates sit at their town's point. Distances are straight lines from the metro area's point, not drive times.
- Publishers change their files, addresses, layouts and terms. Every fact about them here has the date it was read. Check their own pages before you rely on one.

## Built with

Built with Claude Code.

## Licence

The code is MIT licensed. See [LICENSE](LICENSE). The files in `data/` and the data inside the example page are not covered by the MIT licence. Each publisher's own terms apply, as listed in the table above. Statistics Canada asks for this notice: Adapted from Statistics Canada, Canadian Business Counts, with employees, census metropolitan areas and census subdivisions, June 2026 (table 33-10-1176-01), reference period 2026-01. This does not constitute an endorsement by Statistics Canada of this product. The Canadian Geographical Names Database: Contains information licensed under the Open Government Licence - Canada.

Last updated: 2026-12-02
