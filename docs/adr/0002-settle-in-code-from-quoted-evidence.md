# 0002: Settle in code from quoted official evidence

## Status
Accepted

## Context
Settlement disputes are decided by the official record and a rulebook (regular time only, own goals excluded, void when a player did not take part). Models misapply such rules and sometimes read the live feed instead of the report.

## Decision
Agents only extract each stat from the official report and quote the line. Code checks the quote, settles the market by the rulebook and compares the operator's settlement, the latest feed and the official record to decide whether the settlement stands, the feed was corrected, or the feed is still wrong. Still-wrong feeds go to the data team with the evidence attached.

## Consequences
Every answer cites a rule and a report line. Judgement errors that keep a valid quote (reading an own goal as the first goal) remain possible; sampling, the gate and the regression suite target them.
