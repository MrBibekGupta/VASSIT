"""
Multi-Step Compound Instruction Planner & Sequential Executor for VA Assist.
Parses multi-action sentences (English and Nepali), sequences them, propagates context,
and synthesizes composite natural responses.
"""

from __future__ import annotations
import re
from typing import List, Tuple, Dict, Any, Callable, Optional

from .conversation_context import CONVERSATION_CONTEXT
from .response_generator import RESPONSE_GENERATOR

# Conjunctions and action verbs for splitting
SPLIT_PATTERN = re.compile(
    r"""
    (?:\s*,\s*|\s+)(?:and\s+then|and\s+also|then|after\s+that|afterwards)\s+
    |
    (?:\s*,\s*|\s+)and\s+(?=(?:open|search|find|play|pause|mute|unmute|check|tell|show|go\s+to|click|navigate|look|scroll|write|type|read|close)\b)
    |
    (?:\s*,\s*)(?=(?:find|check|tell|open|search|play|pause|mute|unmute)\b)
    |
    (?:\s*,\s*|\s+)(?:अनि|त्यसपछि)\s+
    |
    (?:\s*,\s*|\s+)र\s+(?=(?:खोज|पत्ता|हेर|बन्द|सुरु|रोक्नु|बजाउनु|सुन्नु|खोल्नु))
    """,
    re.IGNORECASE | re.VERBOSE,
)

# Guard list against false positive splits in nouns/titles
PROTECTED_PHRASES = [
    "tom and jerry",
    "rock and roll",
    "romeo and juliet",
    "research and development",
    "science and technology",
    "procter and gamble",
    "bed and breakfast",
]


class MultiStepPlanner:
    """Plans and coordinates multi-step voice instructions."""

    def __init__(self, context=CONVERSATION_CONTEXT, response_gen=RESPONSE_GENERATOR):
        self.context = context
        self.response_gen = response_gen

    def is_compound_command(self, raw_command: str) -> bool:
        """Determine if a user utterance contains multiple actionable commands."""
        clean = (raw_command or "").strip()
        lower = clean.lower()

        # Check protected non-splittable titles
        for prot in PROTECTED_PHRASES:
            if prot in lower:
                return False

        # Must match our split pattern
        parts = SPLIT_PATTERN.split(clean)
        if len(parts) <= 1:
            return False

        # Filter out empty or trivially short snippets
        valid_parts = [p.strip() for p in parts if len(p.strip()) > 2]
        return len(valid_parts) >= 2

    def split_instructions(self, raw_command: str) -> List[str]:
        """Split a compound command into an ordered list of individual instructions."""
        clean = (raw_command or "").strip()
        if not self.is_compound_command(clean):
            return [clean] if clean else []

        raw_parts = SPLIT_PATTERN.split(clean)
        valid_parts = [p.strip() for p in raw_parts if len(p.strip()) > 2]
        return valid_parts

    def execute_plan(
        self,
        raw_command: str,
        dispatch_fn: Callable[[str, bool], Tuple[bool, str]],
    ) -> Tuple[bool, str]:
        """
        Execute sub-steps sequentially, propagating conversation context between them.
        dispatch_fn: callable with signature (command_str, is_sub_step=True) -> (success, response_msg)
        """
        steps = self.split_instructions(raw_command)
        if len(steps) <= 1:
            return dispatch_fn(raw_command, False)

        results: List[Dict[str, Any]] = []
        overall_success = True

        for idx, step in enumerate(steps, 1):
            # Resolve context in the sub-step using any entity set by prior steps
            resolved_step, _ = self.context.resolve_contextual_references(step)

            try:
                ok, response = dispatch_fn(resolved_step, True)
            except Exception as err:
                ok, response = False, f"Step encountered an error: {err}"

            results.append({
                "step_index": idx,
                "original_step": step,
                "resolved_step": resolved_step,
                "success": ok,
                "response": response,
            })

            if not ok:
                overall_success = False
                # If a critical first step like opening a site or searching fails, we may still attempt subsequent read steps or abort.

        # Synthesize a composite natural response
        spoken_responses = [r["response"] for r in results if r["response"]]
        is_nepali = any(ord(c) >= 0x0900 and ord(c) <= 0x097F for c in raw_command)
        composite = self.response_gen.format_composite_response(spoken_responses, is_nepali=is_nepali)

        return overall_success, composite


MULTI_STEP_PLANNER = MultiStepPlanner()
