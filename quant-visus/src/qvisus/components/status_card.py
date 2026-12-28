from qvisus.components.metric_card import metric_card_component


def status_card_component(*, component_id: str, label: str, value: str, subtitle: str | None = None):
    return metric_card_component(component_id=component_id, label=label, value=value, subtitle=subtitle)

