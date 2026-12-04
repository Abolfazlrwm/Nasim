# Cities

The `nasim.cities` package ships **211 Iranian cities across all 31
provinces** as bundled JSON (GeoNames, CC BY 4.0 — see
[data sources](../data-sources.md)), with Persian + English names,
coordinates and populations. The loader validates the dataset against
its schema at import time, so a corrupted file fails fast instead of
surfacing bad coordinates.

## Search

The search is built for how Persian is actually typed: it tolerates
Arabic/Persian letter variants (ي/ی، ك/ک), zero-width non-joiner
differences, Persian vs English digits, whitespace differences and
small typos — then ranks by similarity and population.

```python
from nasim.cities import get_default_repository

repo = get_default_repository()

repo.search("تهران")  # exact-ish match, ranked first
repo.search("tehran", 5)  # English names work too
repo.search("شهرقدس")  # small towns are included
```

## Lookup and ambiguity

`get_by_name` returns a single `City` and raises `CityNotFoundError`
(with a Persian `user_message_fa`) when nothing matches. Some names
exist in more than one province — pass the province to disambiguate:

```python
city = repo.get_by_name("آبیک", "قزوین")
print(city.name_fa, city.province_fa, city.lat, city.lon)
```

!!! note "MCP clients"
    On the [MCP server](../mcp.md) the same repository is exposed as the
    `search_cities` and `get_city` tools; the server instructions tell
    the LLM to resolve city names there before any weather call.
