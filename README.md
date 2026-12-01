# fhiwrapper

A small Python wrapper for the **FHI open statistics API** (Folkehelseinstituttet / Norwegian Institute of Public Health).

- Official docs: <https://github.com/folkehelseinstituttet/Fhi.Statistikk.OpenAPI>
- Swagger (try requests in the browser): <https://statistikk-data.fhi.no/swagger/index.html>

The API is free and open. It has **no API key and no login**.

---

## Install

```powershell
pip install -r requirements.txt
```

The only dependency is [`requests`](https://requests.readthedocs.io/). The whole wrapper is a single file, [`fhi.py`](fhi.py).

---

## The big picture (read this first)

The API is organised in three levels:

```
Source  (a database, e.g. "nokkel" = Folkehelsestatistikk)
  └── Table  (one statistic, e.g. 175 = share of immigrants)
        └── Dimensions  (the axes you filter on: GEO, AAR, KJONN, ALDER, ...)
              └── Categories  (the values: GEO "0" = all of Norway, "03" = Oslo)
```

Getting data always follows the same four steps:

| Step | Question | Method |
|---|---|---|
| 1 | Which databases exist? | `fhi.sources()` |
| 2 | Which tables are in a database? | `fhi.tables("nokkel")` |
| 3 | What can I filter this table on? | `fhi.dimensions("nokkel", 175)` |
| 4 | Give me the numbers | `fhi.data("nokkel", 175, filters)` |

Each step tells you the **codes** you need for the next step.

---

## Step 1 – Sources

```python
from fhi import FHI

fhi = FHI()

for source in fhi.sources():
    print(source["id"], source["title"])
```

```
abr        Abortregisteret (ABR)
daar       Dødsårsaksregisteret (DÅR)
nokkel     Folkehelsestatistikk
msis       Meldingssystem for smittsomme sykdommer (MSIS)
sysvak     Nasjonalt vaksinasjonsregister (SYSVAK)
...
```

You will pass the `id` (e.g. `"nokkel"`) to every other method.

---

## Step 2 – Tables

```python
tables = fhi.tables("nokkel")
for t in tables[:5]:
    print(t["tableId"], t["title"])
```

```
  368  Kreft, nye tilfeller_10aarigLFKB
  619  Kreft, nye tilfeller_ettårig_LFKB
  344  Selvmord femårig
  ...
```

Two useful extras:

```python
fhi.tables("nokkel", modified_after="2026-11-01")  # only recently changed tables
fhi.table("nokkel", 175)                           # info about one table
```

---

## Step 3 – Dimensions (what can I filter on?)

Think of a table as a cube of numbers. Each **dimension** is one side of the cube:

| Code | Meaning | Example categories |
|---|---|---|
| `GEO` | place | `"0"` all of Norway, `"03"` Oslo, `"0301"` Oslo municipality |
| `AAR` | year | `"2025_2025"`, `"2026_2026"` |
| `KJONN` | sex | `"0"` both, `"1"` men, `"2"` women |
| `ALDER` | age | `"0_120"` all ages |
| `MEASURE_TYPE` | which number | `"TELLER"` count, `"RATE"` percent |

Dimensions are **different for every table**, so always look them up:

```python
result = fhi.dimensions("nokkel", 175)

for dim in result["dimensions"]:
    print(dim["code"], dim["label"])
    for cat in dim["categories"][:3]:
        print("   ", cat["value"], cat["label"])
```

```
GEO Geografi
    0            Hele landet
AAR År
    2003_2003    2003
    2004_2004    2004
...
```

Categories can be **nested**. Each category has a `children` list: Norway contains the counties, a county contains its municipalities, and so on.

Some other "what's in this table" methods:

```python
fhi.metadata("nokkel", 175)  # description of the table (text/HTML)
fhi.flags("nokkel", 175)     # what '..', '.', ':' mean in the data
fhi.query("nokkel", 175)     # a request that selects EVERYTHING; good as a template
```

---

## Step 4 – Get the data

You pass a dict with **one filter per dimension**:

```python
from fhi import FHI, bottom

fhi = FHI()

rows = fhi.data("nokkel", 175, {
    "GEO": ["0", "03"],     # Norway and Oslo
    "AAR": bottom(2),       # the 2 newest years
    "KJONN": ["0"],         # both sexes
    "ALDER": ["0_120"],     # all ages
    "LANDBAK": ["100"],     # all world regions
})

for row in rows:
    print(row["Geografi"], row["År"], row["andel (prosent)"])
```

```
Hele landet 2025 21.3671317796201
Hele landet 2026 21.7796318015425
Oslo - Oslove (fylke) 2025 34.9634814784133
Oslo - Oslove (fylke) 2026 34.9698235521755
```

`rows` is a plain Python **list of dicts**, one dict per row. The keys are the column names.

> **Important rules**
> - You must give a filter for **every** dimension in the table. If you forget one, the API tells you which ones it needs.
> - `MEASURE_TYPE` is the exception. Leave it out and the wrapper asks for all measures.
> - CSV values are **strings**. Use `float(row["andel (prosent)"])` to do maths with them.

### The four filter types

| You write | Meaning | Example |
|---|---|---|
| `["0", "03"]` or `item("0", "03")` | exactly these codes | Norway + Oslo |
| `top(n)` | the first *n* categories | `top(1)` |
| `bottom(n)` | the last *n* categories | `bottom(3)` on `AAR` gives the 3 newest years |
| `all_()` / `all_("03*")` | wildcard | everything / codes that start with `03` |

```python
from fhi import item, top, bottom, all_
```

(`all_` has a trailing underscore because `all` is already a built-in Python function.)

### Output formats

| `format=` | You get |
|---|---|
| `"csv2"` (default) | list of dicts with readable labels (`"Hele landet"`) |
| `"csv3"` | list of dicts with codes (`"0"`) |
| `"json-stat2"` | the raw [JSON-stat 2.0](https://json-stat.org/) dict |
| `"parquet"` | raw bytes |

```python
fhi.data("nokkel", 175, filters, format="csv3")
fhi.data("nokkel", 175, filters, max_rows=10000)  # error instead of a huge download
```

---

## Errors

When the API says no, the wrapper raises `FHIError` with the API's explanation:

```python
from fhi import FHI, FHIError

try:
    FHI().data("nokkel", 175, {"GEO": ["0"]})
except FHIError as e:
    print(e)
```

```
400 for .../nokkel/table/175/data: {'RequestInvalidProperty': ['List of supplied
dimensions does not match the required dimensions for this publication.
Required dimensions: GEO,AAR,KJONN,ALDER,LANDBAK']}
```

---

## Examples

Run them in order. Each one builds on the previous one.

| File | What it shows |
|---|---|
| [`example_1_sources.py`](example_1_sources.py) | list all databases |
| [`example_2_tables.py`](example_2_tables.py) | list tables, filter by date |
| [`example_3_dimensions.py`](example_3_dimensions.py) | dimensions, nested categories, flags |
| [`example_4_data.py`](example_4_data.py) | your first real data request |
| [`example_5_filters_and_formats.py`](example_5_filters_and_formats.py) | all filter types, formats, errors |

```powershell
python example_1_sources.py
```

If Norwegian letters (æ, ø, å) look wrong in a Windows terminal, run `$env:PYTHONIOENCODING="utf-8"` first.

---

## Method reference

| Method | HTTP call |
|---|---|
| `sources()` | `GET /Common/source` |
| `tables(source, modified_after=None)` | `GET /{source}/table` |
| `table(source, table_id)` | `GET /{source}/table/{id}` |
| `dimensions(source, table_id)` | `GET /{source}/table/{id}/dimension` |
| `metadata(source, table_id)` | `GET /{source}/table/{id}/metadata` |
| `flags(source, table_id)` | `GET /{source}/table/{id}/flag` |
| `query(source, table_id)` | `GET /{source}/table/{id}/query` |
| `data(source, table_id, filters, format="csv2", max_rows=None)` | `POST /{source}/table/{id}/data` |

Base URL: `https://statistikk-data.fhi.no/api/open/v1`
