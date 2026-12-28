# Plugin Authoring

Plugins register extensions against the shared `Registry`.

Minimal example:

```python
from qvisus.core.registry import Registry


class BrokerDashboardPlugin:
    def register(self, registry: Registry) -> None:
        registry.register_dashboard("portfolio", build_portfolio_dashboard)
```

Current plugin support covers registration. Dynamic discovery and packaging remain intentionally small in the first slice.


