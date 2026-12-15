"""Typed errors raised by robot installation operations."""


class InstallerError(RuntimeError):
    """An install precondition, transaction, or rollback failed."""


class BundleHashError(InstallerError):
    """Base class for bundle checksum conditions requiring user approval."""

    def __init__(self, component: str, message: str):
        self.component = component
        super().__init__(message)


class BundleHashMismatchError(BundleHashError):
    """The binary checksum differs from the value recorded in its manifest."""

    def __init__(self, component: str):
        super().__init__(
            component,
            f"El SHA-256 de {component} no coincide con el manifiesto.",
        )


class BundleHashMissingError(BundleHashError):
    """The manifest has no checksum recorded for the requested binary."""

    def __init__(self, component: str):
        super().__init__(
            component,
            f"El manifiesto SHA-256 del bundle no declara {component}.",
        )
