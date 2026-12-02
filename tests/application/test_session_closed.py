"""A provider whose session gets closed: it is detected, announced once, and its sign-in is opened to ask for it again."""
import os
import threading
import time
import unittest
from unittest.mock import patch

from geekmagic.adapters.providers import claude
from geekmagic.application import config
from geekmagic.core.errors import NoPlanLimits, SignInNeeded, UsageError
from tests.support import AppTestCase, capture_screen, failing, fake_fetchers, usage

CLOSED = SignInNeeded("Claude Code isn't signed in.")
COST_ONLY = NoPlanLimits("Could not find usage lines in /usage output:\nTotal cost: $0.0000")


class SessionClosedTests(AppTestCase):
    @property
    def opened(self):
        return [os.path.basename(argv[0]) for argv, _ in self.terminal.opened]

    def read(self, app, provider="claude", reader=None):
        with fake_fetchers(**{provider: reader or (lambda: usage(10, title=app.providers.titles[provider]))}):
            return app.usage.fetch(provider)

    def read_closed(self, app, times, provider="claude", error=CLOSED):
        for _ in range(times):
            self.read(app, provider, failing(error))

    def test_one_odd_answer_is_not_a_logout_but_two_in_a_row_are(self):
        app = self.make()
        self.read(app)
        self.read_closed(app, 1)
        self.assertEqual((self.opened, self.notes), ([], []), "once could be anything")
        self.read_closed(app, config.SIGNIN_CONFIRM_READS - 1)
        self.assertEqual(self.opened, ["claude"], "its sign-in is opened to ask for it again")
        self.assertIn(("Claude", "Se cerró la sesión: inicia sesión en la ventana que se abrió"), self.notes)

    def test_a_good_read_in_between_starts_the_count_again(self):
        app = self.make()
        self.read_closed(app, 1)
        self.read(app)
        self.read_closed(app, 1)
        self.assertEqual(self.opened, [])

    def test_it_is_announced_once_per_closed_session_not_every_cycle(self):
        app = self.make()
        self.read_closed(app, 6)
        self.assertEqual(self.opened, ["claude"])
        self.assertEqual(len([n for n in self.notes if "Se cerró la sesión" in n[1]]), 1)
        app.usage.reset_backoff()  # (a click: the provider that kept failing is tried at once)
        self.read(app)  # it signed in again
        self.read_closed(app, 2)
        self.assertEqual(self.opened, ["claude", "claude"], "a session closed again later is news again")

    def test_if_no_window_can_be_opened_it_still_says_so(self):
        app = self.make()
        self.terminal.outcome = "failed"
        self.read_closed(app, 2)
        self.assertEqual(self.opened, ["claude"], "it tried")
        self.assertIn(("Claude", "Se cerr\u00f3 la sesi\u00f3n: inicia sesi\u00f3n de nuevo (Opciones > Iniciar sesi\u00f3n)"), self.notes)

    def test_it_is_the_same_for_codex(self):
        app = self.make()
        self.read_closed(app, 2, provider="codex", error=SignInNeeded("Codex could not read account limits."))
        self.assertEqual(self.opened, ["codex"])
        self.assertIn(("Codex", "Se cerró la sesión: inicia sesión en la ventana que se abrió"), self.notes)

    def test_with_the_switch_off_it_only_says_so(self):
        app = self.make()
        app.notifications.auto_signin = False
        self.read_closed(app, 2)
        self.assertEqual(self.opened, [], "no window opened by itself")
        self.assertIn(("Claude", "Se cerró la sesión: inicia sesión de nuevo (Opciones > Iniciar sesión)"), self.notes)
        app.sign_in_action("claude")()  # the menu still does it
        self.assertEqual(self.opened, ["claude"])

    def test_the_switch_is_remembered_and_in_the_menu_command(self):
        app = self.make()
        app.toggle_auto_signin()
        self.assertFalse(app.notifications.auto_signin)
        self.assertFalse(self.store.load()["auto_signin"])
        self.assertFalse(self.make().notifications.auto_signin, "still off after a restart")
        self.assertTrue(self.make(store=type(self.store)(self.tmp / "other.json")).notifications.auto_signin, "on by default")


class NoLimitsMeansSignedOutOnlyForAProviderThatHadThemTests(AppTestCase):
    """Claude Code, signed out, may answer with only its local cost summary (no plan limits) instead of an error."""

    def read(self, app, reader):
        with fake_fetchers(claude=reader):
            return app.usage.fetch("claude")

    def test_after_it_gave_limits_a_cost_summary_means_the_session_closed(self):
        app = self.make()
        self.read(app, lambda: usage(10))
        self.read(app, failing(COST_ONLY))
        self.assertTrue(app.usage.signed_out("claude"))
        self.assertIn("isn't signed in", app.usage.errors["claude"])

    def test_a_provider_never_read_keeps_the_plain_error(self):
        app = self.make()
        self.read(app, failing(COST_ONLY))
        self.assertFalse(app.usage.signed_out("claude"), "an API key has no limits either: that is not a logout")
        self.assertIn("Could not find usage lines", app.usage.errors["claude"])

    def test_it_is_remembered_across_a_restart_through_the_history(self):
        app = self.make()
        self.read(app, lambda: usage(10))
        app.persistence.save()
        again = self.make()
        self.read(again, failing(COST_ONLY))
        self.assertTrue(again.usage.signed_out("claude"), "the readings of the last run say it used to work")

    def test_other_errors_are_not_a_logout(self):
        app = self.make()
        self.read(app, lambda: usage(10))
        self.read(app, failing(UsageError("Timed out waiting for `claude /usage`.")))
        self.assertFalse(app.usage.signed_out("claude"))

    def test_the_closed_session_is_what_the_screen_says_not_a_dimmed_old_reading(self):
        app = self.make()
        self.read(app, lambda: usage(10))
        self.read(app, failing(COST_ONLY))
        screen = app.signin.error_usage("claude")
        self.assertTrue(screen is not None and screen.signin, "the sign-in screen, though it was read before")
        self.read(app, lambda: usage(11))
        self.assertIsNone(app.signin.error_usage("claude"), "signed in again: nothing to say")


class WhileTheScreenIsAwayTests(AppTestCase):
    """With the screen unreachable the worker retries every few seconds: that must not stop the usage from being read."""

    def test_the_usage_keeps_being_read_while_the_screen_is_away(self):
        app = self.make()
        self.locator.reachable = False
        reads = []

        def unplugged(*args, **kwargs):
            raise OSError("no route to the screen")

        app.screen.device.upload = app.screen.device.show_image = unplugged
        saved = (config.RETRY_SECONDS, app.scheduler.interval)
        config.RETRY_SECONDS, app.scheduler.interval = 0.05, 0.4  # a few retries fit in one "moments ago"
        self.addCleanup(lambda: (setattr(config, "RETRY_SECONDS", saved[0]), setattr(app.scheduler, "interval", saved[1])))

        def read():
            reads.append(1)
            return usage(10)

        with fake_fetchers(claude=read, codex=lambda: usage(5, title="Codex")):
            worker = threading.Thread(target=app.scheduler.run, daemon=True)
            worker.start()
            deadline = time.monotonic() + 8
            while len(reads) < 3 and time.monotonic() < deadline:
                time.sleep(0.05)
            app.stop.set()
            app.wake.set()
            worker.join(5)
        self.assertGreaterEqual(len(reads), 3, "it was read again and again, not once and then reused for ever")


class ClaudeReaderTests(unittest.TestCase):
    def test_a_cost_summary_is_no_plan_limits_and_other_text_is_a_plain_error(self):
        with self.assertRaises(NoPlanLimits):
            claude._parse("Total cost:            $0.0000\nTotal duration (API):  0s")
        with self.assertRaises(UsageError) as plain:
            claude._parse("something else entirely")
        self.assertNotIsInstance(plain.exception, NoPlanLimits)
        self.assertEqual(claude._parse("Current session: 42% used").current.pct, 42.0)


if __name__ == "__main__":
    unittest.main()
