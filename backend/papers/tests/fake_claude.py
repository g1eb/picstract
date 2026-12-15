"""A stand-in for the Anthropic client's streaming structured-output call."""

from types import SimpleNamespace
from unittest import mock


def response(parsed=None, stop_reason="end_turn", input_tokens=3000, output_tokens=400, stop_details=None):
    return SimpleNamespace(
        stop_reason=stop_reason, parsed_output=parsed, stop_details=stop_details, _request_id="req_1",
        usage=SimpleNamespace(input_tokens=input_tokens, output_tokens=output_tokens,
                              cache_creation_input_tokens=0, cache_read_input_tokens=0),
    )


def client(returns=None, raises=None) -> mock.MagicMock:
    """`returns`: one response or a list (one per call). `raises`: exception from the call."""
    fake = mock.MagicMock()
    if raises is not None:
        fake.messages.stream.side_effect = raises
    else:
        responses = returns if isinstance(returns, list) else [returns]
        streams = []
        for r in responses:
            stream = mock.MagicMock()
            stream.__enter__.return_value.get_final_message.return_value = r
            streams.append(stream)
        fake.messages.stream.side_effect = streams
    return fake
