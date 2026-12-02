"""What can go wrong reading a provider's usage."""


class UsageError(RuntimeError):
    pass


class SignInNeeded(UsageError):
    """The provider can't be read because you're signed out (or its session expired): signing in again fixes it."""


class NoPlanLimits(UsageError):
    """Claude Code answered, but its /usage has no plan limits in it, only the local cost summary. That is what it says to a
    session that is signed out (as well as to an API key, which has no limits): whether it means "signed out" depends on
    whether this provider could be read before (see UsageService.fetch)."""


class UploadCancelled(Exception):
    """An upload to the screen was aborted because something more urgent (a click) needed it."""
