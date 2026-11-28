"""
Document Analyser for Microsoft Word Assistant.
Extracts and structures actual document content: title, headings, paragraphs,
lists, tables, and statistics. Answers structural questions about the document.
"""

from __future__ import annotations

import logging
import re
from typing import Any, Dict, List, Optional, Tuple

logger = logging.getLogger(__name__)


class DocumentAnalyser:
    """Analyzes opened Word document structure, sections, and metadata."""

    def analyse_document(
        self,
        paragraphs: List[str],
        tables: Optional[List[List[List[str]]]] = None,
        file_path: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Produce a structured breakdown of document contents.
        """
        clean_paras = [p.strip() for p in paragraphs if p and p.strip()]
        total_words = sum(len(re.findall(r"\w+", p)) for p in clean_paras)
        total_chars = sum(len(p) for p in clean_paras)

        if not clean_paras:
            return {
                "title": "Empty Document",
                "is_empty": True,
                "paragraph_count": 0,
                "word_count": 0,
                "character_count": 0,
                "sections": [],
                "headings": [],
                "bullet_items": [],
                "numbered_items": [],
                "table_count": len(tables or []),
                "paragraphs": [],
                "tables": tables or [],
            }

        # 1. Identify Title: usually the first short paragraph or marked line
        title = clean_paras[0] if len(clean_paras[0]) < 120 else "Untitled Document"

        # 2. Extract Headings and Sections
        headings = []
        sections = []
        current_section = {"heading": "Overview", "paragraphs": []}

        bullet_items = []
        numbered_items = []

        for idx, p in enumerate(clean_paras):
            # Check for list items
            if re.match(r"^[\u2022\u25cf\u25cb\-\*]\s+", p):
                bullet_items.append({"index": idx + 1, "text": re.sub(r"^[\u2022\u25cf\u25cb\-\*]\s+", "", p)})
            elif re.match(r"^\d+[\.\)]\s+", p):
                numbered_items.append({"index": idx + 1, "text": re.sub(r"^\d+[\.\)]\s+", "", p)})

            # Heuristic for headings: short line not ending with period, or numbered title
            is_heading = (
                len(p) <= 80
                and not p.endswith((".", "?", "!"))
                and (
                    idx == 0
                    or p.isupper()
                    or p.istitle()
                    or re.match(r"^(?:Section|Chapter|Part|\d+(\.\d+)*)\s+", p, re.I)
                    or any(p.lower().startswith(h) for h in ("introduction", "overview", "background", "methodology", "architecture", "results", "conclusion", "summary", "recommendations"))
                )
            )

            if is_heading and idx > 0:
                headings.append({"index": idx + 1, "text": p})
                if current_section["paragraphs"]:
                    sections.append(current_section)
                current_section = {"heading": p, "paragraphs": []}
            else:
                current_section["paragraphs"].append(p)

        if current_section["paragraphs"]:
            sections.append(current_section)

        return {
            "title": title,
            "is_empty": False,
            "paragraph_count": len(clean_paras),
            "word_count": total_words,
            "character_count": total_chars,
            "sections": sections,
            "headings": headings,
            "bullet_items": bullet_items,
            "numbered_items": numbered_items,
            "table_count": len(tables or []),
            "paragraphs": clean_paras,
            "tables": tables or [],
            "file_path": file_path,
        }

    def answer_document_query(self, query: str, analysis: Dict[str, Any]) -> str:
        """
        Answer user questions about document structure, sections, introduction, or conclusion.
        """
        if analysis.get("is_empty"):
            return "The active document is currently empty."

        q = query.lower().strip()
        paras = analysis.get("paragraphs", [])
        sections = analysis.get("sections", [])
        headings = analysis.get("headings", [])
        word_count = analysis.get("word_count", 0)
        para_count = analysis.get("paragraph_count", 0)

        # 1. Section count
        if any(w in q for w in ("how many sections", "number of sections", "count sections")):
            return f"This document contains {len(sections)} sections and {para_count} paragraphs with approximately {word_count} words."

        # 2. Introduction
        if any(w in q for w in ("summarise the introduction", "summarize the introduction", "read the introduction", "what is the introduction")):
            intro_sec = next((s for s in sections if "intro" in s["heading"].lower()), None)
            if intro_sec and intro_sec["paragraphs"]:
                return f"Introduction: {' '.join(intro_sec['paragraphs'][:2])}"
            if paras:
                return f"Beginning of document: {' '.join(paras[:2])}"
            return "No introduction section found."

        # 3. Conclusion
        if any(w in q for w in ("read the conclusion", "summarise the conclusion", "summarize the conclusion", "what is the conclusion")):
            conc_sec = next((s for s in sections if any(k in s["heading"].lower() for k in ("conclusion", "summary", "recommendation"))), None)
            if conc_sec and conc_sec["paragraphs"]:
                return f"Conclusion: {' '.join(conc_sec['paragraphs'][-2:])}"
            if paras:
                return f"Final paragraph of document: {paras[-1]}"
            return "No conclusion section found."

        # 4. Specific section number (e.g. "what does the second section explain?")
        m_sec_num = re.search(r"(?:first|second|third|fourth|fifth|\b1st\b|\b2nd\b|\b3rd\b|\b4th\b|\b5th\b|\b\d+\b)\s+section", q)
        if m_sec_num:
            num_map = {"first": 0, "1st": 0, "1": 0, "second": 1, "2nd": 1, "2": 1, "third": 2, "3rd": 2, "3": 2, "fourth": 3, "4th": 3, "4": 3, "fifth": 4, "5th": 4, "5": 4}
            matched_str = m_sec_num.group(0).split()[0].lower()
            sec_idx = num_map.get(matched_str, 0)
            if 0 <= sec_idx < len(sections):
                target_sec = sections[sec_idx]
                h_name = target_sec["heading"]
                content_preview = " ".join(target_sec["paragraphs"][:2])
                return f"Section {sec_idx + 1} is '{h_name}'. It explains: {content_preview}"
            return f"The document only has {len(sections)} section(s)."

        # 5. General "What is this document about?"
        title = analysis.get("title", "this document")
        headings_preview = ", ".join(h["text"] for h in headings[:4]) if headings else "several key topics"
        return (
            f"This document is titled '{title}'. It contains {para_count} paragraphs and {word_count} words covering {headings_preview}."
        )


DOCUMENT_ANALYSER = DocumentAnalyser()
