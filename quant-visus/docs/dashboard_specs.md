# Dashboard Specs

Every dashboard is a versioned `DashboardSpec`.

Each spec includes:

- `dashboard_id`
- `title`
- `components`
- `layout`
- `spec_version`

Each component is a `ComponentSpec` with:

- `component_id`
- `kind`
- `payload`
- `metadata`

The renderer consumes these specs only. Business logic belongs in adapters, sources, reducers, or dashboard builders, not in renderers.


