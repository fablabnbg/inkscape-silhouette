"""Characterize the current Graphtec protocol without a physical cutter.

These assertions describe existing behavior, including edge cases that may not
be desirable protocol guarantees. The fake records calls in transport order.
"""

import errno
import io
import unittest
from collections import deque
from unittest import mock

from silhouette import Graphtec
from silhouette.GraphtecProtocol import GraphtecProtocol
from silhouette.Transport import Transport


class FakeTransport(Transport):
    def __init__(self, reads=(), writes=()):
        self.reads = deque(reads)
        self.writes = deque(writes)
        self.calls = []

    def read_bytes(self, size, timeout):
        self.calls.append(('read', size, timeout))
        result = self.reads.popleft() if self.reads else OSError('no data')
        if isinstance(result, Exception):
            raise result
        return result

    def write_bytes(self, data, timeout):
        self.calls.append(('write', data, timeout))
        result = self.writes.popleft() if self.writes else len(data)
        if isinstance(result, Exception):
            raise result
        return result


def cutter_with(transport=None, dry_run=False, inc_queries=False):
    # Avoid discovery/initialization while exercising the real protocol methods.
    cutter = Graphtec.SilhouetteCameo.__new__(Graphtec.SilhouetteCameo)
    GraphtecProtocol.__init__(cutter, log=io.StringIO(), cmdfile=io.BytesIO(),
                              inc_queries=inc_queries, dry_run=dry_run)
    cutter.transport = transport
    return cutter


class ProtocolBaselineTest(unittest.TestCase):
    def test_command_and_escape_framing_and_transcript_filter(self):
        transport = FakeTransport()
        cutter = cutter_with(transport)
        cutter.send_command(['M1,2', b'D3,4'], timeout=321)
        cutter.send_command('FG', is_query=True, timeout=654)
        cutter.send_escape(Graphtec.CMD_ENQ, is_query=True)
        self.assertEqual(transport.calls, [
            ('read', 64, 10), ('write', b'M1,2\x03D3,4\x03', 321),
            ('read', 64, 10), ('write', b'FG\x03', 654),
            ('read', 64, 10), ('write', b'\x1b\x05', 10000),
        ])
        self.assertEqual(cutter.commands.getvalue(), b'M1,2\x03D3,4\x03')

    def test_transcript_includes_queries_when_enabled_and_before_failure(self):
        transport = FakeTransport(writes=[OSError('broken')])
        cutter = cutter_with(transport, inc_queries=True)
        with self.assertRaisesRegex(ValueError, 'OSError: broken'):
            cutter.send_command('FG', is_query=True)
        self.assertEqual(cutter.commands.getvalue(), b'FG\x03')

    def test_dry_run_records_nonqueries_but_only_sends_queries(self):
        transport = FakeTransport()
        cutter = cutter_with(transport, dry_run=True, inc_queries=True)
        cutter.send_command('M1,2')
        cutter.send_command('FG', is_query=True)
        self.assertEqual(cutter.commands.getvalue(), b'M1,2\x03FG\x03')
        self.assertEqual(transport.calls, [('read', 64, 10),
                                           ('write', b'FG\x03', 10000)])

    def test_poll_response_is_logged_and_poll_errors_are_ignored(self):
        transport = FakeTransport(reads=[b'diagnostic\x03', ValueError('poll failed')])
        cutter = cutter_with(transport)
        cutter.write('one')
        cutter.write(b'two')
        self.assertIn('diagnostic', cutter.log.getvalue())
        self.assertEqual(transport.calls, [('read', 64, 10), ('write', b'one', 10000),
                                           ('read', 64, 10), ('write', b'two', 10000)])

    def test_empty_and_invalid_command_inputs(self):
        transport = FakeTransport()
        cutter = cutter_with(transport)
        cutter.send_command([])
        cutter.safe_send_command([])
        self.assertEqual(transport.calls, [('read', 64, 10)])
        self.assertEqual(cutter.commands.getvalue(), b'')
        with self.assertRaisesRegex(TypeError, 'string or bytes'):
            cutter.write(bytearray(b'x'))
        with self.assertRaisesRegex(TypeError, 'string or bytes'):
            cutter.send_command(['valid', 1])
        self.assertEqual(transport.calls, [('read', 64, 10)])

    def test_no_transport_mocks_are_one_shot_and_unknown_write_keeps_pending_response(self):
        cutter = cutter_with(dry_run=True, inc_queries=True)
        cutter.send_escape(Graphtec.CMD_ENQ, is_query=True)
        cutter.write(b'unknown')
        self.assertEqual(cutter.read(), b'0\x03')
        self.assertIsNone(cutter.read())
        self.assertEqual(cutter.get_version(), 'None ')
        self.assertIsNone(cutter.read())
        self.assertEqual(cutter.commands.getvalue(), b'\x1b\x05unknownFG\x03')

    def test_registration_mock_matches_prefix_even_for_nonquery(self):
        for prefix in (b'TB123,', b'TB124,', b'TB23,'):
            with self.subTest(prefix=prefix):
                cutter = cutter_with()
                cutter.write(prefix + b'100,200\x03')
                self.assertEqual(cutter.read(), b'    0\x03')
                self.assertIsNone(cutter.read())
        cutter = cutter_with()
        cutter.write(b'TB12,100\x03', is_query=True)
        self.assertIsNone(cutter.read())

    def test_read_conversion_and_errors(self):
        class LegacyArray:
            def tostring(self):
                return 'legacy'

        transport = FakeTransport(reads=[b'bytes', bytearray(b'array'), 'text',
                                         memoryview(b'view'), LegacyArray(), None,
                                         OSError('disconnected')])
        cutter = cutter_with(transport)
        expected = [b'bytes', bytearray(b'array'), b'text', b'view', b'legacy']
        for value in expected:
            actual = cutter.read(size=12, timeout=34)
            self.assertEqual(actual, value)
            self.assertIs(type(actual), type(value))
        with self.assertRaisesRegex(ValueError, 'read failed: none'):
            cutter.read(size=12, timeout=34)
        with self.assertRaisesRegex(OSError, 'disconnected'):
            cutter.read(size=12, timeout=34)
        self.assertEqual(transport.calls, [('read', 12, 34)] * 7)

    def test_query_reads_once_and_strips_last_byte_without_checking_terminator(self):
        for response, expected in [(b'1.23\x03', '1.23'), (b'abc!', 'abc'),
                                   (b'\x03', None), (b'', None),
                                   (b'\xff\x03', None), (OSError('timeout'), None)]:
            with self.subTest(response=response):
                transport = FakeTransport(reads=[OSError('poll'), response])
                cutter = cutter_with(transport, inc_queries=True)
                self.assertEqual(cutter.send_receive_command('FG', tx_timeout=123,
                                                             rx_timeout=456), expected)
                self.assertEqual(transport.calls, [('read', 64, 10),
                    ('write', b'FG\x03', 123), ('read', 64, 456)])
                self.assertEqual(cutter.commands.getvalue(), b'FG\x03')

    def test_status_requires_terminator_and_decodes_known_or_unknown_response(self):
        for response, expected in [(b'0\x03', 'ready'), (b'other\x03', "b'other'"),
                                   (OSError('timeout'), "b'None'")]:
            with self.subTest(response=response):
                transport = FakeTransport(reads=[OSError('poll'), response])
                cutter = cutter_with(transport)
                self.assertEqual(cutter.status(), expected)
                self.assertEqual(transport.calls, [('read', 64, 10),
                    ('write', b'\x1b\x05', 10000), ('read', 64, 5000)])
        cutter = cutter_with(FakeTransport(reads=[OSError('poll'), b'bad']))
        with self.assertRaisesRegex(ValueError, 'not terminated with 0x03'):
            cutter.status()

    def test_write_chunks_and_partial_writes_use_remaining_data(self):
        data = b'A' * 4096 + b'B' * 1010
        transport = FakeTransport(writes=[1000, 4096, 10])
        cutter = cutter_with(transport)
        progress = []
        cutter.progress_cb = lambda offset, total, message: progress.append((offset, total, message))
        cutter.write(data, timeout=77)
        self.assertEqual(transport.calls, [('read', 64, 10),
            ('write', data[:4096], 77), ('write', data[1000:5096], 77),
            ('write', data[5096:], 77)])
        self.assertEqual(progress, [(1000, len(data), ''), (5096, len(data), '')])
        self.assertEqual(cutter.commands.getvalue(), data)

    def test_zero_write_retries_and_timeout_retries_are_bounded(self):
        timed_out = lambda: OSError(errno.ETIMEDOUT, 'timed out')
        for results, error in [([0] * 6, 'write 3 bytes failed: r=0'),
                               ([timed_out() for _ in range(6)],
                                'repeated timeout \\(ETIMEDOUT\\) after 5 retries')]:
            with self.subTest(error=error):
                transport = FakeTransport(writes=results)
                cutter = cutter_with(transport)
                with mock.patch('silhouette.GraphtecProtocol.time.sleep') as sleep:
                    with self.assertRaisesRegex(ValueError, error):
                        cutter.write(b'abc')
                self.assertEqual(transport.calls, [('read', 64, 10)] +
                                 [('write', b'abc', 10000)] * 6)
                self.assertEqual(sleep.call_args_list, [mock.call(1)] * 5)
                self.assertEqual(cutter.commands.getvalue(), b'abc')

    def test_retry_budget_resets_after_progress(self):
        timeout = OSError(errno.ETIMEDOUT, 'timed out')
        transport = FakeTransport(writes=[0, timeout, 1, 0, timeout, 2])
        cutter = cutter_with(transport)
        with mock.patch('silhouette.GraphtecProtocol.time.sleep') as sleep:
            cutter.write(b'abc')
        self.assertEqual(transport.calls, [('read', 64, 10)] +
            [('write', b'abc', 10000)] * 3 + [('write', b'bc', 10000)] * 3)
        self.assertEqual(sleep.call_args_list, [mock.call(1)] * 4)

    def test_write_errors_and_overreported_count(self):
        for result, exception, message in [
            (-1, ValueError, 'write 3 bytes failed: r=-1'),
            (4, ValueError, 'write all 3 bytes failed: o=4'),
            (OSError(errno.EIO, 'I/O error'), ValueError, 'OSError:.*I/O error'),
            (RuntimeError('gone'), ValueError, 'RuntimeError: gone'),
            (TypeError('bad signature'), TypeError, 'Write Exception:.*bad signature'),
            (AttributeError('missing method'), TypeError, 'Write Exception:.*missing method'),
        ]:
            with self.subTest(result=result):
                transport = FakeTransport(writes=[result])
                cutter = cutter_with(transport)
                with self.assertRaisesRegex(exception, message):
                    cutter.write(b'abc')
                self.assertEqual(transport.calls, [('read', 64, 10),
                                                   ('write', b'abc', 10000)])

    def test_safe_write_splits_at_last_command_boundary_and_waits(self):
        transport = FakeTransport()
        cutter = cutter_with(transport)
        first = b'A' * 600 + b'\x03'
        second = b'B' * 500 + b'\x03'
        third = b'C' * 20 + b'\x03'
        with mock.patch.object(cutter, 'wait_for_ready') as wait:
            cutter.safe_write(first + second + third)
        self.assertEqual(transport.calls, [('read', 64, 10), ('write', first, 10000),
            ('read', 64, 10), ('write', second + third, 10000)])
        self.assertEqual(wait.call_args_list, [mock.call(timeout=120, poll_interval=0.05)] * 2)
        self.assertEqual(cutter.commands.getvalue(), first + second + third)


if __name__ == '__main__':
    unittest.main()
