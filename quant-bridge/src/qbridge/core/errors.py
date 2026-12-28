from __future__ import annotations


class QuantBridgeError(Exception):
    """Base class for QuantBridge failures."""


class AdapterError(QuantBridgeError):
    pass


class AuthenticationError(AdapterError):
    pass


class CapabilityError(QuantBridgeError):
    pass


class ConfigurationError(QuantBridgeError):
    pass


class ContractError(QuantBridgeError):
    pass


class IdempotencyError(QuantBridgeError):
    pass


class RateLimitError(AdapterError):
    pass


class ReconciliationError(QuantBridgeError):
    pass


class SerializationError(QuantBridgeError):
    pass


class WorkflowError(QuantBridgeError):
    pass
