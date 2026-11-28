"""
Document Selector for Microsoft Word Assistant.
Scans standard user directories (Documents, Desktop, Downloads) for .docx files,
resolves spoken names and fuzzy matches, and handles ambiguous file choices.
"""

from __future__ import annotations

import logging
import os
import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from .word_config import STANDARD_SEARCH_DIRS

logger = logging.getLogger(__name__)


class DocumentSelector:
    """Finds, matches, and lists Word documents on the user's filesystem."""

    def __init__(self, search_dirs: Optional[List[Path]] = None):
        self.search_dirs = search_dirs or STANDARD_SEARCH_DIRS

    def find_all_docx_files(self, limit: int = 30) -> List[Path]:
        """Find non-temporary, valid .docx files in search directories."""
        found: List[Path] = []
        seen = set()

        for sdir in self.search_dirs:
            p = Path(sdir).expanduser()
            if not p.is_dir():
                continue
            try:
                for f in p.glob("*.docx"):
                    # Ignore Word temporary lock files starting with ~$
                    if f.name.startswith("~$") or f.name.startswith("."):
                        continue
                    if f.is_file() and str(f.resolve()) not in seen:
                        seen.add(str(f.resolve()))
                        found.append(f)
            except Exception as e:
                logger.debug(f"Error scanning directory {p}: {e}")

        # Sort by modification time, newest first
        try:
            found.sort(key=lambda x: x.stat().st_mtime, reverse=True)
        except Exception:
            pass

        return found[:limit]

    def list_recent_documents(self, limit: int = 5) -> List[Dict[str, Any]]:
        """Return metadata list of recently modified documents."""
        files = self.find_all_docx_files(limit=limit)
        results = []
        for f in files:
            try:
                stat = f.stat()
                results.append({
                    "name": f.name,
                    "stem": f.stem,
                    "path": str(f.resolve()),
                    "size_bytes": stat.st_size,
                    "modified_time": stat.st_mtime,
                    "parent_name": f.parent.name,
                })
            except Exception:
                results.append({
                    "name": f.name,
                    "stem": f.stem,
                    "path": str(f.resolve()),
                    "size_bytes": 0,
                    "modified_time": 0,
                    "parent_name": f.parent.name,
                })
        return results

    def match_document(self, query: str) -> Dict[str, Any]:
        """
        Fuzzy and token match a user's spoken document query against existing .docx files.
        Returns:
            {
                "status": "exact_match" | "best_match" | "ambiguous" | "not_found",
                "matched_path": Optional[str],
                "matched_name": Optional[str],
                "candidates": List[Dict[str, Any]],
                "query": query,
            }
        """
        clean_q = re.sub(r"\.docx$", "", str(query or "").strip().lower())
        # Strip common conversational prefixes
        clean_q = re.sub(
            r"^(?:open|find|load|read|edit|work on|my document|my file|document called|file called|the document|the file)\s+",
            "",
            clean_q,
        ).strip()

        if not clean_q:
            recent = self.list_recent_documents(limit=5)
            return {
                "status": "not_found",
                "matched_path": None,
                "matched_name": None,
                "candidates": recent,
                "query": query,
            }

        all_files = self.find_all_docx_files(limit=50)
        if not all_files:
            return {
                "status": "not_found",
                "matched_path": None,
                "matched_name": None,
                "candidates": [],
                "query": query,
            }

        exact_matches = []
        partial_matches = []

        q_tokens = set(re.findall(r"\w+", clean_q))

        for f in all_files:
            stem_lower = f.stem.lower()

            # 1. Exact match on stem
            if clean_q == stem_lower or clean_q == f.name.lower():
                exact_matches.append(f)
                continue

            # 2. Substring match
            if clean_q in stem_lower:
                partial_matches.append((f, 100))
                continue

            # 3. Token overlap match
            stem_tokens = set(re.findall(r"\w+", stem_lower))
            if q_tokens and stem_tokens:
                overlap = len(q_tokens.intersection(stem_tokens))
                if overlap > 0:
                    score = (overlap / max(len(q_tokens), len(stem_tokens))) * 100
                    if score >= 30:
                        partial_matches.append((f, score))

        if len(exact_matches) == 1:
            best = exact_matches[0]
            return {
                "status": "exact_match",
                "matched_path": str(best.resolve()),
                "matched_name": best.name,
                "candidates": [],
                "query": query,
            }

        if len(exact_matches) > 1:
            candidates = [{"name": f.name, "path": str(f.resolve())} for f in exact_matches]
            return {
                "status": "ambiguous",
                "matched_path": None,
                "matched_name": None,
                "candidates": candidates,
                "query": query,
            }

        if partial_matches:
            # Sort by score descending, then by mtime descending
            partial_matches.sort(
                key=lambda x: (x[1], x[0].stat().st_mtime if x[0].exists() else 0),
                reverse=True,
            )

            # Check if top score is significantly higher than second
            top_file, top_score = partial_matches[0]
            if len(partial_matches) == 1 or (top_score >= 80 and top_score > partial_matches[1][1] + 20):
                return {
                    "status": "best_match",
                    "matched_path": str(top_file.resolve()),
                    "matched_name": top_file.name,
                    "candidates": [{"name": f.name, "path": str(f.resolve())} for f, _ in partial_matches[:4]],
                    "query": query,
                }

            # Ambiguous candidates
            candidates = [{"name": f.name, "path": str(f.resolve())} for f, _ in partial_matches[:4]]
            return {
                "status": "ambiguous",
                "matched_path": None,
                "matched_name": None,
                "candidates": candidates,
                "query": query,
            }

        # No match found - return recent available documents
        recent = self.list_recent_documents(limit=4)
        return {
            "status": "not_found",
            "matched_path": None,
            "matched_name": None,
            "candidates": recent,
            "query": query,
        }


DOCUMENT_SELECTOR = DocumentSelector()
