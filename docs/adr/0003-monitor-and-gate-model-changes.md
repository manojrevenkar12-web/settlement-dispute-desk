# 0003: Monitor live disagreement and gate every model change

## Status
Accepted

## Context
Hosted models change. A provider update can make the agents misread hard cases without any error being raised.

## Decision
The desk learns baseline rates of sample disagreement and evidence rejection in shadow weeks and alerts when a window of live incidents sits four standard errors above them; an alert rolls back to the pinned model. Planned changes replay on labelled incidents and must not add wrong outcomes, cases left for people, or lose eligibility to skip review.

## Consequences
Monitoring needs several samples per incident to see disagreement; the one-sample configuration is blocked by the gate partly for that reason.
