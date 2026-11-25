"""Exception hierarchy shared by the CLI and the MCP server."""


class Print3dError(Exception):
    """Base error. Carries a user-facing hint and a CLI exit code."""

    default_exit_code = 2

    def __init__(self, message: str, hint: str = "", exit_code: int | None = None):
        super().__init__(message)
        self.hint = hint
        self.exit_code = self.default_exit_code if exit_code is None else exit_code


class PrinterUnreachable(Print3dError):
    """The printer did not answer on the network."""


class ControlRefused(Print3dError):
    """The printer refused a control command (e.g. wrong state or code)."""


class PrinterApiError(Print3dError):
    """The printer answered with an error or an unexpected payload."""


class BadInput(Print3dError):
    """The caller supplied invalid input."""


class EnvironmentProblem(Print3dError):
    """A required tool or setting is missing from the local environment."""

    default_exit_code = 3
