"""Persian text normalization for city search.

Since v0.2.0 the implementation lives in :mod:`nasim.text_fa.normalize`
(this module used to hold it); it is re-imported here so the
``nasim.cities.normalize`` import path keeps working.
"""

from nasim.text_fa.normalize import normalize_fa

__all__ = ["normalize_fa"]
