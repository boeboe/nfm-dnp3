"""Tests for master receive address filtering and multi-segment reassembly."""

from unittest.mock import MagicMock

import pytest

from dnp3py.core.config import DNP3Config
from dnp3py.core.exceptions import DNP3ProtocolError
from dnp3py.core.master import DNP3Master
from dnp3py.layers.datalink import (
    START_BYTES,
    ControlByte,
    DataLinkLayer,
    PrimaryFunction,
    SecondaryFunction,
)
from dnp3py.layers.transport import TransportLayer
from dnp3py.utils.crc import CRC16DNP3


def _secondary_frame(dst: int, src: int, func: int) -> bytes:
    """Build a secondary (ACK/NACK) link frame from outstation to master."""
    control = func & 0x0F  # DIR=0, PRM=0
    header = bytearray(START_BYTES)
    header.append(5)
    header.append(control)
    header.extend(dst.to_bytes(2, "little"))
    header.extend(src.to_bytes(2, "little"))
    return bytes(header) + CRC16DNP3.calculate_bytes(header)


def _outstation_user_data_frame(
    dst: int,
    src: int,
    user_data: bytes,
    *,
    confirmed: bool = False,
) -> bytes:
    """Build a primary user-data frame from outstation to master."""
    control = ControlByte.PRM  # DIR=0 (from outstation)
    if confirmed:
        control |= PrimaryFunction.USER_DATA_CONFIRMED
    else:
        control |= PrimaryFunction.USER_DATA_UNCONFIRMED

    length = 5 + len(user_data)
    header = bytearray(START_BYTES)
    header.append(length)
    header.append(control)
    header.extend(dst.to_bytes(2, "little"))
    header.extend(src.to_bytes(2, "little"))

    frame = bytearray(header)
    frame.extend(CRC16DNP3.calculate_bytes(header))
    for i in range(0, len(user_data), 16):
        block = user_data[i : i + 16]
        frame.extend(block)
        frame.extend(CRC16DNP3.calculate_bytes(block))
    return bytes(frame)


def _apdu_response(analog_count: int = 3) -> bytes:
    """
    Minimal RESPONSE APDU: FIR|FIN, function=RESPONSE, IIN=0,
    one g30v2 range of analog_count points (int16 + flag = 3 bytes each).
    """
    # control FIR|FIN seq0 = 0xC0, function RESPONSE = 0x81, IIN = 0x0000
    header = bytearray([0xC0, 0x81, 0x00, 0x00])
    # Object header: g30 v2, qualifier 0x00 (8-bit start-stop)
    start, stop = 0, analog_count - 1
    header.extend([30, 2, 0x00, start, stop])
    for i in range(analog_count):
        # flags ONLINE=0x01, value = i as int16 LE
        header.append(0x01)
        header.extend(i.to_bytes(2, "little", signed=True))
    return bytes(header)


class TestBuildAck:
    def test_build_ack_addresses_and_control(self):
        layer = DataLinkLayer(master_address=9901, outstation_address=10004)
        frame = layer.build_ack()
        assert frame[:2] == START_BYTES
        assert frame[2] == 5  # no user data
        assert frame[3] == ControlByte.DIR | SecondaryFunction.ACK
        assert int.from_bytes(frame[4:6], "little") == 10004
        assert int.from_bytes(frame[6:8], "little") == 9901


class TestMasterReceiveFiltering:
    def setup_method(self):
        self.config = DNP3Config(
            host="127.0.0.1",
            port=20000,
            master_address=9901,
            outstation_address=10004,
            response_timeout=2.0,
            confirm_required=False,
        )
        self.master = DNP3Master(self.config)
        # Pretend we are connected
        self.master._connected = True
        self.master._socket = MagicMock()
        self.sent: list[bytes] = []

        def capture_send(data: bytes) -> None:
            self.sent.append(data)

        self.master._socket.sendall.side_effect = capture_send

    def _inject_frames(self, frames: list[bytes]) -> None:
        """Queue raw frame bytes into the RX path via recv()."""
        blob = bytearray(b"".join(frames))

        def recv(n: int) -> bytes:
            if not blob:
                raise TimeoutError("no more data")
            chunk = bytes(blob[:n])
            del blob[:n]
            return chunk

        # socket.timeout is used by master; make timeout a type that works with except
        self.master._socket.recv.side_effect = recv
        self.master._socket.settimeout = MagicMock()

    def test_ignores_frames_for_other_master(self):
        """Frames addressed to another master must not be accepted as our response."""
        transport = TransportLayer()
        apdu = _apdu_response(3)
        segments = transport.segment(apdu)
        assert len(segments) == 1

        wrong = _outstation_user_data_frame(1, 10004, segments[0])  # dst=1, not 9901
        right = _outstation_user_data_frame(9901, 10004, segments[0])

        # First a wrong-address frame, then the correct one
        self._inject_frames([wrong, right])

        # Avoid real socket.timeout class issues: patch _receive_frame to yield parsed frames
        dl = DataLinkLayer(9901, 10004)
        parsed = []
        for raw in (wrong, right):
            frame, _ = dl.parse_frame(raw)
            parsed.append(frame)

        self.master._receive_frame = MagicMock(side_effect=parsed)

        response = self.master._receive_response(timeout=2.0)
        assert response.final is True
        assert len(response.objects) == 1
        assert response.objects[0].count == 3

    def test_skips_link_ack_then_reads_user_data(self):
        """Link ACK (empty secondary) must not be fed to transport reassembly."""
        transport = TransportLayer()
        segments = transport.segment(_apdu_response(2))
        ack = _secondary_frame(9901, 10004, SecondaryFunction.ACK)
        data = _outstation_user_data_frame(9901, 10004, segments[0])

        dl = DataLinkLayer(9901, 10004)
        frames = [dl.parse_frame(ack)[0], dl.parse_frame(data)[0]]
        self.master._receive_frame = MagicMock(side_effect=frames)

        response = self.master._receive_response(timeout=2.0)
        assert response.objects[0].count == 2

    def test_nack_is_skipped(self):
        """Link NACK has no user data and must not break the receive path."""
        transport = TransportLayer()
        segments = transport.segment(_apdu_response(1))
        nack = _secondary_frame(9901, 10004, SecondaryFunction.NACK)
        data = _outstation_user_data_frame(9901, 10004, segments[0])
        dl = DataLinkLayer(9901, 10004)
        self.master._receive_frame = MagicMock(
            side_effect=[dl.parse_frame(nack)[0], dl.parse_frame(data)[0]]
        )

        response = self.master._receive_response(timeout=2.0)
        assert response.objects[0].count == 1

    def test_reassembles_multi_segment_transport(self):
        """All transport segments must be collected before parsing the APDU."""
        # Build an APDU large enough to force 2 transport segments
        apdu = _apdu_response(80)  # 4 + 5 + 80*3 = 249 bytes exactly on boundary-ish
        transport = TransportLayer()
        segments = transport.segment(apdu, max_payload=100)
        assert len(segments) >= 2

        dl = DataLinkLayer(9901, 10004)
        frames = [
            dl.parse_frame(_outstation_user_data_frame(9901, 10004, seg))[0] for seg in segments
        ]
        # Insert a wrong-master frame between segments — must be ignored
        interloper = dl.parse_frame(
            _outstation_user_data_frame(1, 10004, segments[0])
        )[0]
        frames_with_noise = [frames[0], interloper, *frames[1:]]

        self.master._receive_frame = MagicMock(side_effect=frames_with_noise)
        response = self.master._receive_response(timeout=2.0)

        assert response.objects[0].group == 30
        assert response.objects[0].count == 80

    def test_sends_link_ack_for_confirmed_user_data(self):
        transport = TransportLayer()
        segments = transport.segment(_apdu_response(1))
        raw = _outstation_user_data_frame(9901, 10004, segments[0], confirmed=True)
        dl = DataLinkLayer(9901, 10004)
        self.master._receive_frame = MagicMock(side_effect=[dl.parse_frame(raw)[0]])

        self.master._receive_response(timeout=2.0)

        assert self.sent, "expected a link-layer ACK to be sent"
        ack = self.sent[0]
        assert ack[3] == ControlByte.DIR | SecondaryFunction.ACK
