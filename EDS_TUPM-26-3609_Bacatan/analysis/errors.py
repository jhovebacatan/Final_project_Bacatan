"""Custom errors so the web page can show readable messages."""


class DataError(Exception):
    """Something is wrong with the data file (missing file, missing column, ...)."""


class InsufficientDataError(DataError):
    """There are not enough valid observations to calculate a result."""
