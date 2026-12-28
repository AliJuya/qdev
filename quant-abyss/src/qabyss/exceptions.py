class AbyssError(Exception):
    pass

class UnknownSymbol(AbyssError):
    pass

class MissingMonth(AbyssError):
    pass

class ChecksumMismatch(AbyssError):
    pass

class SchemaVersionMismatch(AbyssError):
    pass

class DataValidationError(AbyssError):
    pass

class ManifestError(AbyssError):
    pass