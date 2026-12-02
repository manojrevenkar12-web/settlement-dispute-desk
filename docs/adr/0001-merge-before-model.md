# 0001: Merge duplicate tickets before any model runs

## Status
Accepted

## Context
One wrong stat in the live feed reaches every operator who offered that market. They each write in, in different words and languages. Working each ticket separately repeats the same investigation many times and fills the queue.

## Decision
Code parses fixture, market and selection from each ticket and merges tickets into incidents. Only tickets the parser cannot read go to a model, whose pick must name a market that exists in that fixture; otherwise a person triages them.

## Consequences
One investigation answers every operator on the incident, so a single mistake also reaches all of them. That is why the evidence checks and the per-category gate sit after merging.
