"""Error types. Each carries the process exit code the CLI should return."""


class NAEError(Exception):
    exit_code = 1


class UnsafePathError(NAEError):
    """A symlink, junction, reparse point, traversal or wrong file type was found."""

    exit_code = 2


class ConflictError(NAEError):
    """The requested operation would overwrite content NAE does not own."""

    exit_code = 2

    def __init__(self, conflicts):
        self.conflicts = list(conflicts)
        super().__init__("; ".join(self.conflicts))


class IntegrityError(NAEError):
    """Package payload, manifest or backup data failed validation."""

    exit_code = 3
