# Renderer Authoring

Renderers consume `DashboardSpec` and return an output string or file artifact.

Current renderer roles:

- `PlotlyRenderer`
  HTML/JS dashboards
- `HtmlReportRenderer`
  file export wrapper around `PlotlyRenderer`

Rules:

1. Renderers do not query sources.
2. Renderers do not compute trading/business logic.
3. Renderers do not mutate upstream contracts.


