"""
fhi.py - a small Python wrapper for FHI's open statistics API.

API docs:  https://github.com/folkehelseinstituttet/Fhi.Statistikk.OpenAPI
Swagger:   https://statistikk-data.fhi.no/swagger/index.html

The whole API is just HTTP requests that return JSON or CSV. This file
wraps each endpoint in one small Python method so you don't have to
build URLs by hand.

Quick start:

    from fhi import FHI

    fhi = FHI()
    fhi.sources()                 # which databases exist?
    fhi.tables("nokkel")          # which tables are in one database?
    fhi.dimensions("nokkel", 175) # what can I filter a table on?
    fhi.data("nokkel", 175, {...})  # get the numbers
"""

import csv
import io

import requests

BASE_URL = "https://statistikk-data.fhi.no/api/open/v1"


class FHIError(Exception):
    """Raised when the API answers with an error (e.g. 400 or 404)."""

# When you ask for data, you must say which values you want for each
# dimension (GEO, AAR, KJONN, ...). The API knows four kinds of filters.
# These tiny functions build them for you.


def item(*codes):
    """Exactly these codes.     item("0", "03")  ->  Norway + Oslo"""
    return {"filter": "item", "values": [str(c) for c in codes]}


def top(n):
    """The first n categories.  top(1)  ->  just the first one"""
    return {"filter": "top", "values": [str(n)]}


def bottom(n):
    """The last n categories.   bottom(3) on AAR  ->  the 3 newest years"""
    return {"filter": "bottom", "values": [str(n)]}


def all_(*patterns):
    """Wildcard match.          all_()  ->  everything,  all_("03*")  ->  codes starting with 03"""
    return {"filter": "all", "values": list(patterns) or ["*"]}


class FHI:
    """Client for the FHI open statistics API. No API key needed."""

    def __init__(self, base_url=BASE_URL, timeout=60):
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        # Reuse the same connection
        self.session = requests.Session()


    def _request(self, method, path, **kwargs):
        url = f"{self.base_url}/{path}"
        response = self.session.request(method, url, timeout=self.timeout, **kwargs)

        if not response.ok:
            # The API explains errors in JSON; pull out the useful part.
            try:
                body = response.json()
                details = body.get("errors") or body.get("detail") or body
            except ValueError:
                details = response.text
            raise FHIError(f"{response.status_code} for {url}: {details}")

        return response

    def _get_json(self, path, params=None):
        return self._request("GET", path, params=params).json()

    # What do we have?

    def sources(self):
        """List all data sources (databases). Each has an 'id' like 'nokkel'."""
        return self._get_json("Common/source")

    def tables(self, source, modified_after=None):
        """List tables in a source. Each has a 'tableId' and a 'title'.

        modified_after: optional date string 'YYYY-MM-DD' to only get
        tables changed after that date.
        """
        params = {"modifiedAfter": modified_after} if modified_after else None
        return self._get_json(f"{source}/table", params)

    def table(self, source, table_id):
        """Info about one table (title, when it was published/modified)."""
        return self._get_json(f"{source}/table/{table_id}")

    # What is inside the table?

    def dimensions(self, source, table_id):
        """The dimensions of a table and every category you can pick.

        Returns the raw API answer: {"dimensions": [{"code", "label",
        "categories": [{"value", "label", "children": [...]}]}]}.
        Categories can be nested (country -> county -> municipality).
        """
        return self._get_json(f"{source}/table/{table_id}/dimension")

    def metadata(self, source, table_id):
        """Description of the table: what it measures, sources, etc."""
        return self._get_json(f"{source}/table/{table_id}/metadata")

    def flags(self, source, table_id):
        """What the special symbols mean ('..' = missing data, ':' = hidden, ...)."""
        return self._get_json(f"{source}/table/{table_id}/flag")

    def query(self, source, table_id):
        """A ready-made request body that selects EVERYTHING in the table.

        Handy as a template: take it, trim the values, and send it to data().
        """
        return self._get_json(f"{source}/table/{table_id}/query")

    # Fetch data

    def data(self, source, table_id, filters, format="csv2", max_rows=None):
        """Download data from a table.

        filters: a dict  {dimension_code: filter}  where filter is one of
            - a list of codes          ["0", "03"]   (same as item("0", "03"))
            - item(...), top(n), bottom(n) or all_(...)
          Every dimension of the table must be included. MEASURE_TYPE
          is the exception: leave it out and you get all measures.

        format:
            "csv2"       -> list of dicts with readable labels  (default)
            "csv3"       -> list of dicts with codes
            "json-stat2" -> the raw JSON-stat 2.0 dict

        max_rows: optional safety limit; the API errors if it would return more.

        Note: CSV values are strings. Convert with float(row["..."]) as needed.
        """
        filters = dict(filters)
        # Needs MEASURE_TYPE, default to all measures
        filters.setdefault("MEASURE_TYPE", all_())

        dimensions = []
        for code, f in filters.items():
            if isinstance(f, (list, tuple)):
                f = item(*f)
            dimensions.append({"code": code, **f})

        body = {"dimensions": dimensions, "response": {"format": format}}
        if max_rows is not None:
            body["response"]["maxRowCount"] = max_rows

        response = self._request("POST", f"{source}/table/{table_id}/data", json=body)

        if format.startswith("csv"):
            # FHI's uses ; as separator
            text = response.content.decode("utf-8-sig")
            return list(csv.DictReader(io.StringIO(text), delimiter=";"))
        if format == "json-stat2":
            return response.json()
        return response.content
