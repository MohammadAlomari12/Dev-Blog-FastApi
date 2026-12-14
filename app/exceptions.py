class DataStoreError(RuntimeError):
    """Raised when the configured JSON data store cannot be used."""


class PostNotFoundError(LookupError):
    pass


class UnknownAuthorError(ValueError):
    pass


class UnknownCategoryError(ValueError):
    pass


class AuthorNameMismatchError(ValueError):
    pass
