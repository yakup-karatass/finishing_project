import pytest

from pydantic import ValidationError

from simulators.ns3.messages import (
    IPCMessage,
    MessageType,
    InitPayload,
    StepPayload,
    StatePayload
)


def test_message_roundtrip():

    message = IPCMessage(

        type=MessageType.STEP,

        payload={
            "delta_time_s": 0.1
        }
    )

    decoded = IPCMessage.decode(
        message.encode()
    )

    assert decoded == message


def test_message_framing():

    message = IPCMessage(
        type=MessageType.STOP
    )

    assert message.encode().endswith(
        b"\n"
    )


def test_invalid_message_type():

    with pytest.raises(ValidationError):

        IPCMessage(type="UNKNOWN")


def test_invalid_duration():

    with pytest.raises(ValidationError):

        InitPayload(duration_s=-1)


def test_invalid_step():

    with pytest.raises(ValidationError):

        StepPayload(delta_time_s=0)


def test_valid_state():

    state = StatePayload(

        simulation_time_s=2,

        events_processed=20,

        finished=True
    )

    assert state.finished is True