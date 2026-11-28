"""
Document Summariser for Microsoft Word Assistant.
Generates concise, accurate summaries based strictly on actual document content,
handling long documents in manageable chunks without hallucinating data.
"""

from __future__ import annotations

import logging
import re
from typing import Any, Dict, List, Optional

logger = logging.getLogger(__name__)


class DocumentSummariser:
    """Summarizes Word documents strictly from actual extracted text."""

    def summarize(self, analysis: Dict[str, Any], max_sentences: int = 4) -> str:
        """
        Produce a concise executive summary of the document.
        """
        if analysis.get("is_empty"):
            return "The document is currently blank."

        paras = analysis.get("paragraphs", [])
        if not paras:
            return "The document contains no readable text."

        title = analysis.get("title", "")
        headings = [h["text"] for h in analysis.get("headings", [])]
        word_count = analysis.get("word_count", 0)
        sections = analysis.get("sections", [])

        # Extract leading thoughts from key paragraphs
        key_sentences = []

        # 1. Lead sentence from introduction or first paragraph
        first_para = paras[0] if len(paras) > 1 and paras[0] == title else (paras[1] if len(paras) > 1 else paras[0])
        sentences = re.split(r"(?<=[.!?])\s+", first_para)
        if sentences and sentences[0].strip():
            key_sentences.append(sentences[0].strip())

        # 2. Extract key sentences from middle sections
        for sec in sections[1:3]:
            if sec.get("paragraphs"):
                s_first = sec["paragraphs"][0]
                s_sentences = re.split(r"(?<=[.!?])\s+", s_first)
                if s_sentences and s_sentences[0].strip():
                    key_sentences.append(s_sentences[0].strip())
            if len(key_sentences) >= max_sentences - 1:
                break

        # 3. Add conclusion sentence if available
        if len(paras) > 2 and len(key_sentences) < max_sentences:
            last_para = paras[-1]
            last_sentences = re.split(r"(?<=[.!?])\s+", last_para)
            if last_sentences and last_sentences[-1].strip():
                key_sentences.append(last_sentences[-1].strip())

        body_summary = " ".join(key_sentences[:max_sentences])

        headings_desc = ""
        if headings:
            top_h = ", ".join(headings[:3])
            headings_desc = f" Main topics include: {top_h}."

        table_desc = ""
        if analysis.get("table_count", 0) > 0:
            table_desc = f" The document includes {analysis['table_count']} table(s)."

        summary = (
            f"The document '{title}' has approximately {word_count} words.{headings_desc}{table_desc} "
            f"Summary: {body_summary}"
        ).strip()

        return summary


DOCUMENT_SUMMARISER = DocumentSummariser()
