# Candidate review and interrupted qualification evidence

Requested candidate: `bb069b8c93bccd7e83d867bae9e2a65a827dfc89`.
Validated test-only successor: `4e3282a2d34a878bed83a4b5c38e448f017ec971`.
The successor changes only watchdog-test controller isolation, not runtime code.

- `original-candidate/`: original source patch, local checks, failed Linux release
  validation and retained wrapper/network failures with successful follow-ups.
- `validated-candidate/`: complete passing local/release checks, package hashes,
  engineering review, prior acceptance controls, instrumentation disposition,
  fixed campaign and correlation scripts, and operator interruption decision.
- `source/`: reviewed runner/contract/test files for both candidates.
- `interrupted-campaign.tar.gz`: every raw report from the stopped attempt,
  including quiet-period process samples, 111 complete trials and one interruption.
  This is ineligible evidence, not a 200-trial qualification pass.
- `isolated-campaign/`: user-authorized Docker pause/restore records, all 422
  isolation checks, completed fixed campaign/analysis scripts, arithmetic audit,
  session correlation review, numerical summary, disposition and trial-order plot.
- `isolated-campaign-raw.tar.gz`: all 200 successful trial reports, four quiet
  intervals, per-session evidence and summaries, and individual raw-file checksums.
  Numerical limits pass; strong harness serial dependence leaves statistical
  qualification inconclusive. The earlier interrupted attempt is not pooled.
- `SHA256.json`: checksums of every other compact-bundle file.

Nine CI wheels and one source distribution remain in the external evidence
folder identified by the [report](../qualification_campaign_2026-09-23.md).
Joshua Myers's independent review remains pending. No publishing or promotion.

All eight containers were restored to their original running/unpaused states.
The completed campaign is 200 trials over 2026-09-24 00:21–03:43 UTC
(September 23 local time). Independent review and production promotion remain open.
