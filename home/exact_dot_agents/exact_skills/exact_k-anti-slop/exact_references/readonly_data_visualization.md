# Data displays

For charts, quantitative tables, metrics, and benchmarks.
Start from the decision/comparison — use a table or sentence when a chart only decorates.

## Measurements

- Identify measure, unit, population/denominator, time window, filters, and source whenever they affect interpretation;
  never compare unlike populations or windows silently.
- Distinguish zero, missing, unavailable, and `n/a`; keep gaps visible and label estimates/interpolation.
- Define aggregates; include sample size, uncertainty, and variation instead of cherry-picking a favorable average.
  Distinguish relative `%` change from percentage-point change; an undefined baseline is not infinite gain.
- Benchmarks must name version, workload, environment, and metric; never imply causation or hide a material tradeoff in another measure.

## Visual comparison

- Zero baseline whenever bar length encodes magnitude (label interval/range bars explicitly).
  Line/scatter plots may restrict range if clearly labelled.
- Align comparable panels on a common scale (or state differences); label log scales and unit changes;
  prefer separate aligned plots over dual axes.
- Keep category ordering and color meaning consistent; avoid 3D/perspective/area/volume distortion, smoothing over real discontinuities, or hiding inconvenient categories.
- Provide accessible text or a table conveying purpose and caveats; never hide essential values solely on hover.
  Use `~/.agents/skills/k-anti-slop/references/accessibility.md` for rendered colors/controls.

Trace displayed values, labels, comparisons, and the headline back to inputs before calling them accurate. Ref: [GOV.UK chart guidance](https://analysisfunction.civilservice.gov.uk/policy-store/data-visualisation-charts/).
