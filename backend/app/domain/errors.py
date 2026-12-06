class IngestionError(ValueError):
    pass


class UnsafeSQLError(ValueError):
    pass


class BudgetExceededError(Exception):
    pass


class NoEvidenceError(Exception):
    pass
