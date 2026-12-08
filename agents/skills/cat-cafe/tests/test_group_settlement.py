import contextlib
from pathlib import Path
import signal
import sys
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import server


class RemnantDeliveryTests(unittest.TestCase):
    def setUp(self):
        self.record = server.LaunchRecord.from_dict("/test", {
            "pid": 41, "data_dir": "/test", "generation": "launch",
            "domain": server._observation_domain().to_dict(),
        })
        self.assertIsInstance(self.record, server.LaunchedRecord)

    def test_pidfd_delivery_requires_group_and_generation_on_the_open_handle(self):
        for group, carries in ((41, True), (41, False), (99, True)):
            with self.subTest(group=group, carries=carries), contextlib.ExitStack() as stack:
                events = []
                def observe(name, result):
                    def observed(*args, **kwargs):
                        events.append((name, args))
                        return result
                    return observed

                stack.enter_context(patch.object(server.sys, "platform", "linux"))
                stack.enter_context(patch.object(server.os, "pidfd_open", observe("open", 8), create=True))
                stack.enter_context(patch.object(server.os, "getpgid", observe("group", group)))
                stack.enter_context(patch.object(server, "_carries_launch", observe("token", carries)))
                stack.enter_context(patch.object(server.signal, "pidfd_send_signal", observe("deliver", None),
                                                create=True))
                stack.enter_context(patch.object(server.os, "close", observe("close", None)))
                expected = [("open", (57,)), ("group", (57,))]
                if group == 41:
                    expected.append(("token", (57, "launch")))
                    if carries:
                        expected.append(("deliver", (8, signal.SIGKILL)))
                expected.append(("close", (8,)))
                self.assertEqual(server._signal_launch_member(self.record, 57, signal.SIGKILL), carries and group == 41)
                self.assertEqual(events, expected)

    def test_failed_start_uses_bound_delivery_with_nondefault_child_waits(self):
        for at_spawn, now in ((False, signal.SIG_DFL), (True, signal.SIG_IGN)):
            handle = Mock(pid=41)
            with self.subTest(at_spawn=at_spawn, now=now), patch.object(server.signal, "getsignal", return_value=now), \
                    patch.object(server, "_signal_unreaped_group", side_effect=AssertionError("unpinned group")), \
                    patch.object(server, "_child_exited", return_value=False), \
                    patch.object(server, "_signal_launch_member", return_value=True) as deliver:
                self.assertTrue(server._signal_failed_start(handle, self.record, signal.SIGTERM, at_spawn))
            deliver.assert_called_once_with(self.record, 41, signal.SIGTERM)

    def test_darwin_unavailable_identity_keeps_the_record_without_delivery(self):
        library = Mock()
        with patch.object(server.sys, "platform", "darwin"), patch.object(server, "_HOST_IS_DARWIN", True), \
                patch.object(server.ctypes, "CDLL", return_value=library), \
                patch.object(server, "_in_process_domain", return_value=True), \
                patch.object(server, "_state_superseded", return_value=False), \
                patch.object(server, "_live_members", return_value=[57]), \
                patch.object(server, "_darwin_member_token", side_effect=server.ServerError("unavailable")), \
                patch.object(server.os, "killpg", side_effect=AssertionError("group is unpinned")):
            self.assertEqual(server._settlement_status(self.record, kill=True), (False, False))
        library.proc_signal_with_audittoken.assert_not_called()

    def test_partial_darwin_group_census_is_inconclusive(self):
        for output in ("", "55 41\ntruncated", "55 ?"):
            with self.subTest(output=output), patch.object(server.sys, "platform", "darwin"), \
                    patch.object(server, "_run_ps", return_value=Mock(returncode=0, stdout=output)):
                with self.assertRaises(server.ServerError):
                    server._group_members(41)
