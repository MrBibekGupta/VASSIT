"""
High-Fidelity Mock for Microsoft Word COM Automation.
Used for automated test suites where Word COM access is sandboxed or Word is not installed.
Simulates Word.Application, Document, Paragraphs, Selection, Styles, and physical disk persistence.
"""

from __future__ import annotations

import io
import os
import zipfile
from pathlib import Path
from typing import Any, Dict, List, Optional


def create_minimal_docx_bytes(text_content: str = "") -> bytes:
    """Create genuine, minimal, readable .docx binary package bytes in memory."""
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        # [Content_Types].xml
        content_types = (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
            '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">\n'
            '  <Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>\n'
            '  <Default Extension="xml" ContentType="application/xml"/>\n'
            '  <Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>\n'
            '</Types>'
        )
        zf.writestr("[Content_Types].xml", content_types)

        # _rels/.rels
        rels = (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">\n'
            '  <Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>\n'
            '</Relationships>'
        )
        zf.writestr("_rels/.rels", rels)

        # word/document.xml
        escaped_text = (
            text_content.replace("&", "&amp;")
            .replace("<", "&lt;")
            .replace(">", "&gt;")
            .replace('"', "&quot;")
        )
        paragraphs_xml = ""
        for line in escaped_text.split("\n"):
            if line.strip():
                paragraphs_xml += f"<w:p><w:r><w:t>{line.strip()}</w:t></w:r></w:p>"
            else:
                paragraphs_xml += "<w:p/>"

        doc_xml = (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
            '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">\n'
            f'  <w:body>{paragraphs_xml}</w:body>\n'
            '</w:document>'
        )
        zf.writestr("word/document.xml", doc_xml)

    return buf.getvalue()


class MockFont:
    def __init__(self):
        self.Bold = False
        self.Italic = False
        self.Underline = 0
        self.Size = 11


class MockListFormat:
    def __init__(self):
        self.is_bullet = False
        self.is_number = False

    def ApplyBulletDefault(self):
        self.is_bullet = True
        self.is_number = False

    def ApplyNumberDefault(self):
        self.is_number = True
        self.is_bullet = False


class MockParagraphFormat:
    def __init__(self):
        self.Alignment = 0


class MockRange:
    def __init__(self, doc: MockDocument, text: str = ""):
        self.doc = doc
        self._text = text
        self.Font = MockFont()
        self.ListFormat = MockListFormat()

    @property
    def Text(self) -> str:
        return self._text

    @Text.setter
    def Text(self, val: str):
        self._text = str(val or "")

    def Delete(self):
        self._text = ""


class MockParagraph:
    def __init__(self, doc: MockDocument, text: str = ""):
        self.doc = doc
        self.Range = MockRange(doc, text)


class MockParagraphsCollection:
    def __init__(self, doc: MockDocument):
        self.doc = doc

    @property
    def Count(self) -> int:
        return len(self.doc._paragraphs)

    def __iter__(self):
        return iter(self.doc._paragraphs)

    def __call__(self, index: int) -> MockParagraph:
        # 1-based index in Word COM
        if 1 <= index <= len(self.doc._paragraphs):
            return self.doc._paragraphs[index - 1]
        raise IndexError(f"Paragraph index out of range: {index}")


class MockContentFind:
    def __init__(self, doc: MockDocument):
        self.doc = doc
        self.Replacement = MockRange(doc)

    def ClearFormatting(self):
        pass

    def Execute(self, FindText="", ReplaceWith="", Replace=0, Forward=True, Wrap=1):
        full_text = self.doc.Content.Text
        if FindText in full_text:
            new_text = full_text.replace(FindText, ReplaceWith)
            self.doc.Content.Text = new_text
            self.doc._sync_paragraphs_from_text(new_text)
            return True
        return False


class MockContent:
    def __init__(self, doc: MockDocument):
        self.doc = doc
        self.Find = MockContentFind(doc)

    @property
    def Text(self) -> str:
        lines = [p.Range.Text for p in self.doc._paragraphs]
        return "\r\n".join(lines)

    @Text.setter
    def Text(self, val: str):
        self.doc._sync_paragraphs_from_text(str(val or ""))


class MockSelection:
    def __init__(self, doc: MockDocument):
        self.doc = doc
        self.Font = MockFont()
        self.ParagraphFormat = MockParagraphFormat()
        self.Range = MockRange(doc)
        self.Style = "Normal"

    def TypeText(self, text: str):
        if not self.doc._paragraphs:
            self.doc._paragraphs.append(MockParagraph(self.doc, text))
        else:
            last_p = self.doc._paragraphs[-1]
            last_p.Range.Text += text

    def TypeParagraph(self):
        self.doc._paragraphs.append(MockParagraph(self.doc, ""))

    def ClearFormatting(self):
        self.Font.Bold = False
        self.Font.Italic = False
        self.Font.Underline = 0
        self.Font.Size = 11
        self.Style = "Normal"


class MockDocument:
    def __init__(self, app: MockWordApplication, name: str = "Document1"):
        self.app = app
        self.Name = name
        self.FullName = name
        self._paragraphs: List[MockParagraph] = [MockParagraph(self, "")]
        self.Tables: List[Any] = []
        self.Content = MockContent(self)

    def _sync_paragraphs_from_text(self, text: str):
        lines = text.replace("\r\n", "\n").replace("\r", "\n").split("\n")
        self._paragraphs = [MockParagraph(self, line) for line in lines if line]
        if not self._paragraphs:
            self._paragraphs = [MockParagraph(self, "")]

    def Activate(self):
        self.app.ActiveDocument = self

    def SaveAs2(self, file_path: str, FileFormat: int = 16):
        p = Path(file_path).resolve()
        p.parent.mkdir(parents=True, exist_ok=True)
        docx_bytes = create_minimal_docx_bytes(self.Content.Text)
        with open(p, "wb") as f:
            f.write(docx_bytes)
        self.FullName = str(p)
        self.Name = p.name

    def SaveCopyAs(self, file_path: str):
        p = Path(file_path).resolve()
        p.parent.mkdir(parents=True, exist_ok=True)
        docx_bytes = create_minimal_docx_bytes(self.Content.Text)
        with open(p, "wb") as f:
            f.write(docx_bytes)

    @property
    def Paragraphs(self) -> MockParagraphsCollection:
        return MockParagraphsCollection(self)

    def Close(self, SaveChanges: bool = False):
        if self in self.app.Documents._docs:
            self.app.Documents._docs.remove(self)


class MockDocumentsCollection:
    def __init__(self, app: MockWordApplication):
        self.app = app
        self._docs: List[MockDocument] = []

    @property
    def Count(self) -> int:
        return len(self._docs)

    def Add(self) -> MockDocument:
        doc = MockDocument(self.app, name=f"Document{len(self._docs) + 1}")
        self._docs.append(doc)
        self.app.ActiveDocument = doc
        return doc

    def Open(self, file_path: str) -> MockDocument:
        p = Path(file_path).resolve()
        doc = MockDocument(self.app, name=p.name)
        doc.FullName = str(p)
        if p.is_file():
            try:
                # If valid zipfile / docx, extract text from word/document.xml
                with zipfile.ZipFile(p, "r") as zf:
                    if "word/document.xml" in zf.namelist():
                        import xml.etree.ElementTree as ET
                        xml_data = zf.read("word/document.xml")
                        tree = ET.fromstring(xml_data)
                        text_parts = []
                        for node in tree.iter():
                            if node.tag.endswith("}t") and node.text:
                                text_parts.append(node.text)
                        full_content = "\n".join(text_parts)
                        doc._sync_paragraphs_from_text(full_content)
            except Exception:
                pass
        self._docs.append(doc)
        self.app.ActiveDocument = doc
        return doc


class MockWordApplication:
    """Mock of win32com Word.Application."""

    def __init__(self):
        self.Visible = False
        self.Documents = MockDocumentsCollection(self)
        self.ActiveDocument: Optional[MockDocument] = None
        self._selection: Optional[MockSelection] = None

    @property
    def Selection(self) -> MockSelection:
        if self.ActiveDocument is None:
            self.Documents.Add()
        if self._selection is None or self._selection.doc != self.ActiveDocument:
            self._selection = MockSelection(self.ActiveDocument)
        return self._selection
