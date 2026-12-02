"""Contract-shaped answers: three states, as-of versions, numeric anchors."""

from .channels import ChannelBook
from .compose import compose
from .contract import AnswerContract, AsOf, Channel, NumericAnchor, VersionNote
from .scope import out_of_scope
from .slot_synthesis import SynthesizedAnswer, synthesize_contract

__all__ = [
    "AnswerContract",
    "AsOf",
    "Channel",
    "ChannelBook",
    "NumericAnchor",
    "SynthesizedAnswer",
    "VersionNote",
    "compose",
    "out_of_scope",
    "synthesize_contract",
]
