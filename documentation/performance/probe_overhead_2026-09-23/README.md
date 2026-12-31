# Instrumentation disposition evidence

`decision.json` records the diagnostic-separation fallback. Neither complete
30-pair probe experiment established the numerical 1% bound.

- `serializer-only`: frozen candidate 8db6906, full raw trials in the tarball,
  summary, predeclared experiment and independent arithmetic check.
- `rss-cadence`: frozen candidate ce10163, separate full raw trials and parent
  profiling observations; no rows pooled with the first campaign.
- `acceptance-profile`: final candidate bb069b8, 96 focused checks, full primary
  and both dense validation trials. These are not qualification samples.

The saved drivers preserve the absolute checkout paths used on the reference
Mac. To repeat locally, copy a driver into a new sibling evidence directory,
retain the pinned checkout/runtime and native-build manifest, and use a fresh
output location. Do not overwrite retained reports. Relocating the bundle
requires updating the driver paths and recording the new script identity.
`SHA256.json` covers each retained file, including raw-trial archives.
