class QuantMythError(Exception):
    pass


class DataContractError(QuantMythError):
    pass


class LeakageError(QuantMythError):
    pass


class WarmupError(QuantMythError):
    pass


class FeatureRegistrationError(QuantMythError):
    pass


class DependencyUnavailableError(QuantMythError):
    pass
