"""
Example 1: What data sources does FHI have?

A "source" is a database. Its 'id' (e.g. "nokkel") is what you pass
to every other function.
"""

from fhi import FHI

fhi = FHI()

for source in fhi.sources():
    print(f"{source['id']:10} {source['title']}")
