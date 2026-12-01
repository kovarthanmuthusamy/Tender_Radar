"""The sources a run reads, in this order.

A new source is added here only after its access check is recorded in docs/sources.md.
"""

from tender_radar.collect.sources.base import Source
from tender_radar.collect.sources.hk_gld import HkGld
from tender_radar.collect.sources.kr_alio import KrAlio

SOURCES: tuple[Source, ...] = (KrAlio(), HkGld())
