"""Failure-injection tests for Bluetooth transport resource ownership."""

import asyncio
import threading
import unittest
from unittest import mock

from silhouette.BLETransport import BLETransport
from silhouette.Transport import BluetoothTransport


class BluetoothCleanupTest(unittest.TestCase):
    def test_failures_close_socket_and_preserve_original_error(self):
        for stage in ("timeout", "connect", "wrapper"):
            for error_type in (RuntimeError, KeyboardInterrupt):
                with self.subTest(stage=stage, error=error_type):
                    error = error_type("original")
                    sock = mock.Mock()
                    sock.close.side_effect = OSError("close failed")
                    if stage == "timeout":
                        sock.settimeout.side_effect = error
                    elif stage == "connect":
                        sock.connect.side_effect = error

                    class Wrapper(BluetoothTransport):
                        def __init__(self, *args, **kwargs):
                            if stage == "wrapper":
                                raise error
                            super().__init__(*args, **kwargs)

                    with mock.patch.object(Wrapper, "is_available", return_value=True), \
                         mock.patch("silhouette.Transport.socket.socket", return_value=sock), \
                         mock.patch("silhouette.Transport.socket.AF_BLUETOOTH", 1, create=True), \
                         mock.patch("silhouette.Transport.socket.BTPROTO_RFCOMM", 1, create=True):
                        with self.assertRaises(error_type) as raised:
                            Wrapper.connect("address", timeout=1)
                    self.assertIs(raised.exception, error)
                    sock.close.assert_called_once_with()

    def test_success_transfers_socket_ownership(self):
        sock = mock.Mock()
        with mock.patch.object(BluetoothTransport, "is_available", return_value=True), \
             mock.patch("silhouette.Transport.socket.socket", return_value=sock), \
             mock.patch("silhouette.Transport.socket.AF_BLUETOOTH", 1, create=True), \
             mock.patch("silhouette.Transport.socket.BTPROTO_RFCOMM", 1, create=True):
            transport = BluetoothTransport.connect("address", timeout=1)
        self.assertIs(transport.sock, sock)
        sock.close.assert_not_called()
        transport.close()
        sock.close.assert_called_once_with()


class BLECleanupTest(unittest.TestCase):
    def test_failed_connect_and_handshake_disconnect_and_stop_worker(self):
        for stage in ("connect", "handshake"):
            with self.subTest(stage=stage):
                error = RuntimeError(stage)
                client = mock.Mock()
                client.is_connected = False
                client.disconnect = mock.AsyncMock()

                async def connect():
                    if stage == "connect":
                        raise error
                    client.is_connected = True

                client.connect = connect
                instances = []

                class TestTransport(BLETransport):
                    def __init__(self):
                        super().__init__()
                        instances.append(self)

                    async def _async_scan_for_match(self, *args, **kwargs):
                        return [object()]

                    @classmethod
                    def _select_device(cls, devices, **kwargs):
                        return devices[0]

                    def _make_client(self, device, timeout):
                        return client

                    async def _finish_connect(self, *args, **kwargs):
                        raise error

                with mock.patch.object(TestTransport, "is_available", return_value=True):
                    with self.assertRaises(RuntimeError) as raised:
                        TestTransport.connect()
                self.assertIs(raised.exception, error)
                client.disconnect.assert_awaited_once_with()
                self.assertTrue(instances[0]._loop.is_closed())
                self.assertFalse(instances[0]._thread.is_alive())

    def test_interruption_closes_transport_and_preserves_original_error(self):
        error = KeyboardInterrupt("interrupted")
        instances = []

        class TestTransport(BLETransport):
            def __init__(self):
                super().__init__()
                instances.append(self)

            def _submit(self, coroutine, timeout=None):
                if not self._closed and self.client is None:
                    coroutine.close()
                    raise error
                return super()._submit(coroutine, timeout)

        with mock.patch.object(TestTransport, "is_available", return_value=True):
            with self.assertRaises(KeyboardInterrupt) as raised:
                TestTransport.connect()
        self.assertIs(raised.exception, error)
        self.assertTrue(instances[0]._loop.is_closed())
        self.assertFalse(instances[0]._thread.is_alive())

    def test_cleanup_failure_does_not_mask_connection_error(self):
        error = KeyboardInterrupt("original")
        transport = mock.Mock()
        transport._async_connect.return_value = object()
        transport._submit.side_effect = error
        transport.close.side_effect = RuntimeError("close failed")
        with mock.patch.object(BLETransport, "is_available", return_value=True), \
             mock.patch.object(BLETransport, "__new__", return_value=transport):
            with self.assertRaises(KeyboardInterrupt) as raised:
                BLETransport.connect()
        self.assertIs(raised.exception, error)
        transport.close.assert_called_once_with()

    def test_failed_thread_start_closes_loop(self):
        for error_type in (RuntimeError, KeyboardInterrupt):
            with self.subTest(error=error_type):
                loop = asyncio.new_event_loop()
                error = error_type("start failed")
                thread = mock.Mock()
                thread.start.side_effect = error
                thread.is_alive.return_value = False
                with mock.patch("silhouette.BLETransport.asyncio.new_event_loop", return_value=loop), \
                     mock.patch("silhouette.BLETransport.threading.Thread", return_value=thread):
                    with self.assertRaises(error_type) as raised:
                        BLETransport()
                self.assertIs(raised.exception, error)
                self.assertTrue(loop.is_closed())

    def test_interrupted_loop_start_stops_worker(self):
        error = KeyboardInterrupt("startup interrupted")
        loop = asyncio.new_event_loop()
        event = threading.Event()
        event.wait = mock.Mock(side_effect=error)
        real_event = threading.Event
        calls = []

        def make_event():
            calls.append(None)
            return event if len(calls) == 1 else real_event()

        with mock.patch("silhouette.BLETransport.asyncio.new_event_loop", return_value=loop), \
             mock.patch("silhouette.BLETransport.threading.Event", side_effect=make_event):
            with self.assertRaises(KeyboardInterrupt) as raised:
                BLETransport()
        self.assertIs(raised.exception, error)
        self.assertTrue(loop.is_closed())

    def test_submit_cancels_future_on_interrupt(self):
        transport = BLETransport()
        future = mock.Mock()
        error = KeyboardInterrupt("interrupted")
        future.result.side_effect = error
        coroutine = transport._async_disconnect()
        try:
            with mock.patch("silhouette.BLETransport.asyncio.run_coroutine_threadsafe", return_value=future):
                with self.assertRaises(KeyboardInterrupt) as raised:
                    transport._submit(coroutine)
            self.assertIs(raised.exception, error)
            future.cancel.assert_called_once_with()
        finally:
            coroutine.close()
            transport.close()


if __name__ == "__main__":
    unittest.main()
