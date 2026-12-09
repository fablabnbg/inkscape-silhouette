# (c) 2013,2014 jw@suse.de
# (c) 2016 juewei@fabmail.org
# (c) 2016 Alexander Wenger
# (c) 2017 Johann Gail
#
# Distribute under GPLv2 or ask.
#
# 2026-12-09  (mr_sven) Refactor whole Graphtec class and split factory/proto/app-level

"""Graphtec command framing and I/O over an already selected transport."""

import math
import sys
import time

from silhouette.JobControl import JobCancelled, JobControl

# End Of Text - marks the end of a command
CMD_ETX = b'\x03'
# Escape - send escape command
CMD_ESC = b'\x1b'

### Escape Commands
# End Of Transmission - will initialize the device,
CMD_EOT = b'\x04'
# Enquiry - Returns device status
CMD_ENQ = b'\x05'
# Negative Acnoledge - Returns device tool setup
CMD_NAK = b'\x15'
# Interrupts, executed immediately even with buffered data (Cameo 4 and later,
# as used by Silhouette Studio's "action_interrupt" commands)
CMD_PAUSE  = b'\x07'
CMD_RESUME = b'\x08'
CMD_CANCEL = b'\x09'

#   1   mm =   20 SU
#   1   in =  508 SU
#   8.5 in = 4318 SU
#  11   in = 5588 SU


def _mm_2_SU(mm: float) -> int:
    """Convert mm to SU (SilhuetteUnit) using round

    Parameters
    ----------
        mm : int, float
            input millimetre

    Returns
    -------
        int
            output SU
    """
    return round(mm * 20.0)


def _inch_2_SU(inch):
    """Convert inch to SU (SilhuetteUnit) using round

    Parameters
    ----------
        inch : int, float
            input inch

    Returns
    -------
        int
            output SU
    """
    return round(inch * 508.0)


class GraphtecProtocol:
    """Protocol I/O using a transport supplied by the caller."""

    def __init__(
        self,
        log=sys.stderr,
        cmdfile=None,
        inc_queries=False,
        dry_run=False,
        progress_cb=None,
        job_control=None,
    ):
        # used for mocking some responses
        self.mock_responses = {
            CMD_ESC + b"\x05": b"0" + CMD_ETX,
            b"FG" + CMD_ETX: b"None " + CMD_ETX,
        }
        self.mock_regmark_prefixes = (b"TB123,", b"TB124,", b"TB23,")
        self.mock_regmark_response = b"    0" + CMD_ETX

        self.transport = None
        self.log = log
        self.commands = cmdfile
        self.inc_queries = inc_queries
        self.dry_run = dry_run
        self.progress_cb = progress_cb
        self.mock_response = None
        self.job_control = job_control
        self.job_chunk_mm = 50.0

    def to_bytes(self, b_or_s) -> bytes:
        """Ensure a value is bytes."""
        if isinstance(b_or_s, str):
            return b_or_s.encode()
        if isinstance(b_or_s, bytes):
            return b_or_s
        raise TypeError("Value must be a string or bytes.")

    def delimit_commands(self, cmd_or_list: str | list[str]) -> bytes:
        """Convert commands into a delimited byte sequence."""
        lst = cmd_or_list if isinstance(cmd_or_list, list) else [cmd_or_list]
        return b"".join(self.to_bytes(c) + CMD_ETX for c in lst)

    def write(self, data, is_query=False, timeout=10000):
        """Send a command to the device. Long commands are sent in chunks of 4096 bytes.
        A nonblocking read() is attempted before write(), to find spurious diagnostics."""

        data = self.to_bytes(data)

        # Capture command to transcript if there is one:
        if self.commands and ((not is_query) or self.inc_queries):
            self.commands.write(data)

        # If there is no device, the only thing we might need to do is mock
        # a response:
        if self.transport is None:
            if data in self.mock_responses:
                self.mock_response = self.mock_responses[data]
            elif data.startswith(self.mock_regmark_prefixes):
                self.mock_response = self.mock_regmark_response
            return

        # If it is a dry run and not a query, we also do nothing:
        if self.dry_run and not is_query:
            return

        # robocut/Plotter.cpp:73 says: Send in 4096 byte chunks. Not sure where I got this from, I'm not sure it is actually necessary.
        try:
            resp = self.read(timeout=10)  # poll the inbound buffer
            if resp:
                print(f"response before write('{data!s}'): '{resp!s}'", file=self.log)
        except:
            pass
        # endpoint = 0x01
        chunksz = 4096
        r = 0
        o = 0
        msg = ""
        retry = 0
        while o < len(data):
            if o:
                if self.progress_cb:
                    self.progress_cb(o, len(data), msg)
                elif self.log:
                    self.log.write(f" {int(100.0 * o / len(data))}% {msg!s}\r")
                    self.log.flush()
            chunk = data[o : o + chunksz]
            try:
                r = self.transport.write_bytes(chunk, timeout)
            except TypeError as te:
                # write() got an unexpected keyword argument 'interface'
                raise TypeError(
                    f"Write Exception: {type(te)!s}, {te!s} transport={type(self.transport)!s}"
                )
            except AttributeError as ae:
                # write() got an unexpected keyword argument 'interface'
                raise TypeError(
                    f"Write Exception: {type(ae)!s}, {ae!s} transport={type(self.transport)!s}"
                )

            except Exception as e:
                # raise USBError(_str_error[ret], ret, _libusb_errno[ret])
                # usb.core.USBError: [Errno 110] Operation timed
                # print("Write Exception: %s, %s errno=%s" % (type(e), e, e.errno), file=s.log)
                import errno

                is_etimedout = False
                try:
                    is_etimedout = e.errno == errno.ETIMEDOUT
                except Exception as ee:
                    msg += f"s.dev.write Error:  {ee!s}"
                if is_etimedout:
                    # Bounded like the r==0 retry below: a persistently unresponsive
                    # link (e.g. a flaky Bluetooth connection) must not retry forever
                    # -- this used to be an unconditional `continue`, i.e. an infinite
                    # loop on a link that never recovers.
                    if retry < 5:
                        time.sleep(1)
                        retry += 1
                        msg += "t"
                        continue
                    else:
                        raise ValueError(
                            f"write {len(chunk)} bytes failed: repeated timeout (ETIMEDOUT) after {int(retry)} retries"
                        )
                # Any other exception (e.g. BLETimeoutError/BLEDisconnectedError
                # from the BLE transport, neither of which sets errno==ETIMEDOUT)
                # must not fall through silently: without this raise, execution
                # continued past this block using a *stale* value of r from a
                # previous iteration, discarding the real exception and reporting
                # a meaningless "r=0"-style error instead of what actually failed.
                raise ValueError(
                    f"write {len(chunk)} bytes failed: {type(e).__name__!s}: {e!s}"
                )
            else:
                if len(msg):
                    msg = ""
                    self.log.write("\n")

            # print("write([%d:%d], len=%d) = %d" % (o,o+chunksz, len(chunk), r), file=s.log)
            if r == 0 and retry < 5:
                time.sleep(1)
                retry += 1
                msg += "r"
            elif r <= 0:
                raise ValueError(f"write {len(chunk)} bytes failed: r={int(r)}")
            else:
                retry = 0
            o += r

        if o != len(data):
            raise ValueError(f"write all {len(data)} bytes failed: o={int(o)}")

    def send_command(self, cmd, is_query=False, timeout=10000):
        """Sends a command or a list of commands"""
        self.write(self.delimit_commands(cmd), is_query=is_query, timeout=timeout)

    def send_escape(self, esc, is_query=False):
        """Sends a Escape Command"""
        self.write(CMD_ESC + esc, is_query=is_query)  # Concatenation will typecheck

    def read(self, size=64, timeout=5000):
        """Low level read method, returns response as bytes"""
        # endpoint = 0x82
        data = None
        if self.transport is None:
            data = self.mock_response
            self.mock_response = None
            if data is None:
                return None
        else:
            data = self.transport.read_bytes(size, timeout)
        if data is None:
            raise ValueError("read failed: none")
        if isinstance(data, (bytes, bytearray)):
            return data
        elif isinstance(data, str):
            return data.encode()
        else:
            try:
                return data.tobytes()  # with py3
            except:
                return data.tostring().encode()  # with py2/3 - dropped in py39

    def try_read(self, size=64, timeout=1000):
        ret = None
        try:
            ret = self.read(size=size, timeout=timeout)
            print(f"try_read got: '{ret!s}'")
        except:
            pass
        return ret

    def send_receive_command(self, cmd, tx_timeout=10000, rx_timeout=1000):
        """Sends a query and returns its response as a string"""
        self.send_command(cmd, is_query=True, timeout=tx_timeout)
        try:
            resp = self.read(timeout=rx_timeout)
            if len(resp) > 1:
                return resp[:-1].decode()
        except:
            pass
        return None

    # Abstract function gets overridden in SilhouetteCameo
    def status(self) -> str:
        return "None"

    def wait_for_ready(self, timeout=30, poll_interval=2.0, verbose=False):
        # get_version() is likely to timeout here...
        # if verbose: print("device version: '%s'" % s.get_version(), file=sys.stderr)
        state = self.status()
        if self.dry_run:
            # not actually sending commands, so don't really care about being ready
            return state
        npolls = int(timeout / poll_interval)
        for i in range(1, npolls):
            if state == "ready":
                break
            if state == "None":
                raise NotImplementedError("Waiting for ready but no device exists.")
            if verbose:
                print(
                    f" {int(i)}/{int(npolls)}: status={state!s}\r",
                    end="",
                    file=sys.stderr,
                )
            if verbose == False:
                if state == "unloaded":
                    print(
                        f" {int(i)}/{int(npolls)}: please load media ...\r",
                        end="",
                        file=sys.stderr,
                    )
                elif i > npolls / 3:
                    print(
                        f" {int(i)}/{int(npolls)}: status={state!s}\r",
                        end="",
                        file=sys.stderr,
                    )
            time.sleep(poll_interval)
            state = self.status()
        if verbose:
            print(file=sys.stderr)
        return state

    # Abstract function gets overridden in SilhouetteCameo
    def supports_interrupts(self) -> bool:
        return False

    def safe_write(self, data):
        """
        Wrapper for write with special emphasis not overloading the cutter
        with long commands.
        Use this only for commands, not queries.
        """

        data = self.to_bytes(data)

        # Silhouette Studio uses packet size of maximal 3k, 1k is default
        safemaxchunksz = 1024
        if self.job_control is not None:
            return self._controlled_write(data, safemaxchunksz)
        so = 0
        while so < len(data):
            safechunksz = min(safemaxchunksz, len(data) - so)
            candidate = data[so : so + safechunksz]
            # strip string candidate of unfinished command at its end
            safechunk = candidate[0 : (candidate.rfind(CMD_ETX) + 1)]
            self.write(data=safechunk, is_query=False)
            self.wait_for_ready(timeout=120, poll_interval=0.05)
            so += len(safechunk)

    def _controlled_write(self, data, maxbytes):
        """safe_write() honouring the job control between short chunks."""
        limit = _mm_2_SU(self.job_chunk_mm) if self.job_chunk_mm else None
        chunks = list(self._distance_chunks(data, maxbytes, limit))
        durations = []
        done = 0
        for i, (chunk, length) in enumerate(chunks):
            if i:
                self._job_checkpoint(chunks[i - 1][0], done, len(data))
            start = time.time()
            self.write(data=chunk, is_query=False)
            self._wait_chunk_done(chunk, timeout=120, poll_interval=0.05)
            durations.append((time.time() - start, length))
            done += len(chunk)
        self.job_control.progress(len(data), len(data))
        if durations:
            slowest = max(durations)
            print(
                f"\nsent {len(durations)} chunks (max {(limit or 0) / 20.0:.0f} mm each): "
                f"{sum(d for d, _ in durations) / len(durations):.2f} s average, "
                f"slowest {slowest[0]:.2f} s for {slowest[1] / 20.0:.0f} mm",
                file=self.log,
            )

    def _wait_chunk_done(
        self, chunk, timeout=120, poll_interval=0.05, pause_timeout=10
    ):
        """wait_for_ready() for a chunk of a controlled job: while the device
        is still busy, pause / resume / cancel it with interrupt commands."""
        ctl = self.job_control
        interrupts = self.supports_interrupts() and not self.dry_run
        paused = False
        busy = 0.0
        while True:
            if interrupts and ctl.is_cancelled():
                if not paused:
                    self.send_escape(CMD_PAUSE)
                # The device lifts the tool when it pauses. Cancelling before the
                # pause is complete leaves the tool down.
                state = self._wait_for_state(
                    ("paused", "ready"),
                    timeout=pause_timeout,
                    poll_interval=poll_interval,
                )
                print(f"\nstatus before cancel: {state!s}", file=self.log)
                if state == "ready":
                    # The chunk was done before the pause: nothing left to abort.
                    self.send_escape(CMD_RESUME)
                    self._cancel_lift = self._lift_cmd(chunk)
                    raise JobCancelled("job cancelled while cutting")
                self.send_escape(CMD_CANCEL)
                print("job cancelled by interrupt", file=self.log)
                print(
                    f"status after cancel: {self.wait_for_ready(timeout=30, poll_interval=0.5)!s}",
                    file=self.log,
                )
                raise JobCancelled("job cancelled while cutting")
            if interrupts and ctl.is_paused() != paused:
                paused = ctl.is_paused()
                self.send_escape(CMD_PAUSE if paused else CMD_RESUME)
                print(
                    f"\njob {'paused' if paused else 'resumed'} by interrupt",
                    file=self.log,
                )
                if paused:
                    ctl.notify_paused()
            if paused:
                ctl.wait_while_paused(timeout=poll_interval)
                continue
            state = self.status()
            if state == "ready" or self.dry_run or busy >= timeout:
                return state
            time.sleep(poll_interval)
            busy += poll_interval

    def _wait_for_state(self, states, timeout, poll_interval):
        """Poll the status until it is one of states, or timeout seconds."""
        waited = 0.0
        state = self.status()
        while state not in states and waited < timeout:
            time.sleep(poll_interval)
            waited += poll_interval
            state = self.status()
        return state

    @staticmethod
    def _distance_chunks(data, maxbytes, limit):
        """Split delimited commands into chunks of at most maxbytes bytes and
        limit SU of tool travel. Longer M/D strokes are split into collinear
        pieces. Yields (chunk, travel in SU)."""
        chunk, travel, pos = b"", 0.0, None
        for cmd in data.split(CMD_ETX)[:-1]:
            pieces = [(cmd, 0.0)]
            if cmd[:1] in (b"M", b"D"):
                try:
                    y, x = (int(v) for v in cmd[1:].split(b","))
                except ValueError:
                    y = x = None
                if y is not None:
                    if pos is not None:
                        dist = math.hypot(y - pos[0], x - pos[1])
                        n = max(1, math.ceil(dist / limit)) if limit else 1
                        pieces = [
                            (
                                cmd[:1]
                                + (
                                    f"{round(pos[0] + (y - pos[0]) * k / n)},"
                                    f"{round(pos[1] + (x - pos[1]) * k / n)}"
                                ).encode("ascii"),
                                dist / n,
                            )
                            for k in range(1, n + 1)
                        ]
                    pos = (y, x)
            for piece, length in pieces:
                piece += CMD_ETX
                if chunk and (
                    len(chunk) + len(piece) > maxbytes
                    or (limit and travel + length > limit)
                ):
                    yield chunk, travel
                    chunk, travel = b"", 0.0
                chunk += piece
                travel += length
        if chunk:
            yield chunk, travel

    @staticmethod
    def _lift_cmd(sent):
        """Command lifting the tool where it is, if the last stroke left it down."""
        cmds = sent.rstrip(CMD_ETX).split(CMD_ETX)
        for cmd in reversed(cmds):
            if cmd[:1] == b"D":
                return b"M" + cmd[1:]
            if cmd[:1] == b"M":
                return None
        return None

    def _job_checkpoint(self, sent, done, total):
        """Called between two chunks, while the device is idle:
        honour pause and cancel requests of the job control."""
        ctl = self.job_control
        if ctl is None:
            return
        ctl.progress(done, total)
        if ctl.is_paused() and not ctl.is_cancelled():
            lift = self._lift_cmd(sent)
            if lift:
                self.send_command(lift)
            print(f"\njob paused at {int(100.0 * done / total)}%", file=self.log)
            ctl.notify_paused()
            ctl.wait_while_paused()
            if not ctl.is_cancelled():
                print("job resumed", file=self.log)
        if ctl.is_cancelled():
            self._cancel_lift = self._lift_cmd(sent)
            raise JobCancelled(f"job cancelled at {int(100.0 * done / total)}%")

    def safe_send_command(self, cmd):
        data = self.delimit_commands(cmd)
        if len(data) == 0:
            return
        self.safe_write(data)
