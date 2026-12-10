"""
VAssist Nepali Interaction Module
=================================
Isolated Nepali-language conversational and voice command layer for VAssist.
Supports Devanagari Nepali, common Romanized Nepali, and mixed Nepali-English
utterances while reusing existing VAssist command execution and Nepali TTS.
"""

from .nepali_interaction import handle_nepali_interaction, is_nepali_input
from .nepali_commands import NEPALI_COMMANDS, get_command_inventory_count

__all__ = [
    "handle_nepali_interaction",
    "is_nepali_input",
    "NEPALI_COMMANDS",
    "get_command_inventory_count",
]
