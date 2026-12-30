"""The meter may advertise only an update offered for its own Store package."""
import json
from pathlib import Path
import unittest
from unittest.mock import Mock, call, patch

from token_speedometer import store_updates as updates


class StoreIntegrationTests(unittest.TestCase):
    def test_only_the_registered_production_product_can_start_a_query(self):
        identity = json.loads((Path(__file__).resolve().parents[1] / "tools/store-identity.json").read_text())
        self.assertEqual(updates.STORE_FAMILY, identity["PackageFamilyName"])
        self.assertEqual(updates.PRODUCT_ID, identity["StoreId"])
        with patch.object(updates.ctypes, "WinDLL", create=True) as load:
            for family in (None, "Etincelles.TokenMeter.NativeTest_4hwt246nmd3da",
                           "Etincelles.TokenMeter.Test_4hwt246nmd3da", updates.STORE_FAMILY + ".other"):
                with self.subTest(family=family), patch.object(updates, "package_family", return_value=family):
                    self.assertFalse(updates.is_store_product())
                    with self.assertRaises(OSError):
                        updates.StoreQuery(123)
            load.assert_not_called()

    def test_native_call_uses_the_window_and_releases_its_full_pointer_once(self):
        with patch.object(updates, "package_family", return_value=updates.STORE_FAMILY), \
                patch.object(updates.ctypes, "WinDLL", create=True) as load:
            dll = load.return_value
            dll.BeginUpdateCheck.return_value = handle = 2**40 + 1
            dll.PollUpdateCheck.return_value = 1
            query = updates.StoreQuery(123)
            self.assertEqual(query.poll(), 1)
            query.close()
            query.close()
            load.assert_called_once_with(str(Path(updates.sys.executable).resolve().with_name("StoreUpdates.dll")))
            dll.BeginUpdateCheck.assert_called_once_with(123)
            dll.PollUpdateCheck.assert_called_once_with(handle)
            dll.EndUpdateCheck.assert_called_once_with(handle)
            dll.BeginUpdateCheck.return_value = None
            with self.assertRaises(OSError):
                updates.StoreQuery(123)

    def test_listing_is_fixed_and_falls_back_to_the_same_https_product(self):
        with patch.object(updates.os, "startfile", create=True) as launch:
            updates.open_listing()
            launch.assert_called_once_with("ms-windows-store://pdp/?ProductId=9NPH99L94WFN")
            launch.reset_mock()
            launch.side_effect = [OSError("Store unavailable"), None]
            updates.open_listing()
            self.assertEqual(launch.call_args_list, [
                call("ms-windows-store://pdp/?ProductId=9NPH99L94WFN"),
                call("https://apps.microsoft.com/detail/9NPH99L94WFN")])


class TrackerTests(unittest.TestCase):
    def setUp(self):
        self.clock = self.enter_patch("time").monotonic
        self.clock.return_value = 100
        self.start = self.enter_patch("StoreQuery")
        self.query = self.start.return_value
        self.report = Mock()
        self.window = Mock(return_value=123)
        self.tracker = updates.UpdateTracker(self.window, self.report)
        self.addCleanup(self.tracker.close)

    def enter_patch(self, name):
        patcher = patch.object(updates, name)
        self.addCleanup(patcher.stop)
        return patcher.start()

    def tick(self, when):
        self.clock.return_value = when
        self.tracker.tick()

    def test_quiet_startup_then_periodic_recheck_with_current_window(self):
        self.query.poll.side_effect = [updates.PENDING, 1, 0]
        self.tick(104)
        self.start.assert_not_called()
        self.tick(105)
        self.report.assert_not_called()
        self.tick(106)
        self.report.assert_called_once_with(True, False)
        self.tick(106 + 6 * 3600 - 1)
        self.start.assert_called_once_with(123)
        self.window.return_value = 456
        self.tick(106 + 6 * 3600)
        self.assertEqual(self.start.call_args_list, [call(123), call(456)])
        self.assertEqual(self.report.call_args_list, [call(True, False), call(False, False)])
        self.assertEqual(self.query.close.call_count, 2)

    def test_user_action_joins_pending_check_without_duplicate_requests(self):
        self.query.poll.side_effect = [updates.PENDING, updates.PENDING, 1]
        self.tick(105)
        self.tracker.check_now()
        self.tick(106)
        self.tracker.check_now()
        self.tick(107)
        self.start.assert_called_once()
        self.report.assert_called_once_with(True, True)
        self.query.close.assert_called_once()

    def test_timeout_or_unavailable_store_never_means_up_to_date(self):
        self.query.poll.return_value = updates.PENDING
        self.tick(105)
        self.tick(135)
        self.query.close.assert_called_once()
        self.tick(136)
        self.start.assert_called_once()
        self.start.side_effect = [OSError("offline"), AttributeError("API unavailable"), self.query]
        self.query.poll.return_value = -1
        for now in (137, 138, 139):
            self.tracker.check_now()
            self.tick(now)
        self.assertEqual(self.report.call_args_list, [call(None, False)] + [call(None, True)] * 3)
        self.assertEqual(self.query.close.call_count, 2)

    def test_exit_cancels_pending_query_without_showing_a_notice(self):
        self.query.poll.return_value = updates.PENDING
        self.tracker.check_now()
        self.tick(100)
        self.tracker.close()
        self.tracker.close()
        self.query.close.assert_called_once()
        self.report.assert_not_called()
