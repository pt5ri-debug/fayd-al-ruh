"""Doc's Studio service: the Tk-free half of the document window.

This is where the Studio's work actually happens: open a document, hold it, ask
the local vision model about it, and report honestly when the model cannot
answer. The window only collects a file and a question and shows the result, so
all of this is testable with no display -- and, through the injected
``runner``/``client`` seam, with no model and no weights either.

The service never stands up a second AI: :meth:`DocsStudioService.set_ask` lets
the chat window hand it *its own* assistant, so a document can also be discussed
with the project's grounded assistant and its knowledge base. The vision model is
the Studio's own reading, and every answer carries
:data:`core.docs_model.HEADER` so it is never mistaken for a cited extract.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any

from core.docs_model import (
    DEFAULT_DOCS_MODEL,
    HEADER,
    DocsModelStatus,
    DocsModelUnavailable,
    LlamaCppDocsClient,
    docs_model_status,
    download_model,
    spec_names,
    spec_summaries,
)
from core.docs_studio import (
    MAX_PAGES_PER_REQUEST,
    SUPPORTED_SUFFIXES,
    TRANSCRIBE_QUESTION,
    DocsStudioError,
    LoadedDocument,
    batch_pages,
    build_vision_messages,
    load_document,
    select_pages,
)
from core.paths import docs_models_dir

#: The standing instruction given to the vision model. It is asked to answer from
#: the document only, to quote when it helps, and to say plainly when the answer
#: is not in the pages it was shown -- the honest failure mode.
SYSTEM_PROMPT = (
    "You are Doc's Studio, a careful document-reading assistant. You are shown a "
    "document's extracted text and images of its pages. Answer the user's question "
    "using only what the document contains. Quote the document's own words when "
    "they matter. If the answer is not in the pages you were given, say so plainly "
    "instead of guessing. Answer in the language of the question."
)

#: The placeholder used when the model produced nothing wordbearing, so an answer
#: is never a header with an empty body.
DOCS_EMPTY = "The model returned no text for this question."

#: The fixed instruction that asks the vision model to *summarise* a document,
#: rather than answer a narrow question about it.
SUMMARY_QUESTION = (
    "Summarise this document for a careful reader: its purpose, its main findings, "
    "and the concrete facts it states. Keep it to a short paragraph or a few "
    "bullets, and say when a page has no readable text."
)

#: A summary is the local vision model's reading, not a cited extract, so it says so.
SUMMARY_HEADER = "Summary by the local vision model (not cited sources)."

#: The grounded path borrows the project's own assistant, whose answer carries
#: citations; the header keeps that distinction visible beside the model's reading.
GROUNDED_HEADER = "Grounded answer from the project's sources (cited)."


@dataclass(frozen=True)
class DocAnswer:
    """One answer about a document, ready for the window or the terminal."""

    ok: bool
    question: str
    text: str
    filename: str = ""
    pages_used: tuple[int, ...] = ()
    message: str = ""
    header: str = HEADER

    def summary(self) -> str:
        """A one-block, human-readable report."""
        if not self.ok:
            return f"Could not answer: {self.message}"
        pages = ", ".join(str(number) for number in self.pages_used) or "—"
        return f"{self.header}\n{self.text}\n\n(pages read: {pages})"


@dataclass(frozen=True)
class DocReading:
    """A transcription of a document's vision pages, ready for the window."""

    ok: bool
    text: str
    filename: str = ""
    pages_read: tuple[int, ...] = ()
    message: str = ""
    header: str = HEADER

    def summary(self) -> str:
        """A one-block, human-readable report."""
        if not self.ok:
            return f"Could not read the document: {self.message}"
        pages = ", ".join(str(number) for number in self.pages_read) or "—"
        return f"{self.header}\n{self.text}\n\n(pages read: {pages})"


@dataclass
class OpenDocument:
    """A document the service is holding open, plus what it knows about it."""

    document: LoadedDocument
    key: str = ""
    reading: DocReading | None = None
    """The last transcription of its image pages, when one has been made."""

    @property
    def filename(self) -> str:
        return self.document.filename

    @property
    def summary(self) -> str:
        return self.document.summary()


class DocsStudioService:
    """Open documents and answer questions about them with the local vision model."""

    def __init__(
        self,
        *,
        root: Path | str | None = None,
        model_root: Path | str | None = None,
        client: LlamaCppDocsClient | None = None,
        runner: Any = None,
        ask: Callable[[str], str] | None = None,
    ) -> None:
        self.root = Path(root) if root is not None else None
        self.model_root = model_root
        self._documents: dict[str, OpenDocument] = {}
        self._order: list[str] = []
        self._ask = ask
        self._client = client or LlamaCppDocsClient(
            root=model_root, runner=runner, model=DEFAULT_DOCS_MODEL
        )

    # --- documents ------------------------------------------------------
    def open_document(
        self,
        path: str | Path,
        *,
        key: str = "",
        render: bool = True,
        normalize: bool = False,
    ) -> OpenDocument:
        """Load ``path`` and remember it under ``key`` (defaults to its path)."""
        document = load_document(path, render=render, normalize=normalize)
        identifier = key or str(Path(path).expanduser().resolve())
        if identifier not in self._documents:
            self._order.append(identifier)
        opened = OpenDocument(document=document, key=identifier)
        self._documents[identifier] = opened
        return opened

    def documents(self) -> tuple[OpenDocument, ...]:
        """The open documents, in the order they were opened."""
        return tuple(self._documents[key] for key in self._order if key in self._documents)

    def get(self, key: str) -> OpenDocument | None:
        return self._documents.get(key)

    def close_document(self, key: str) -> bool:
        """Forget one document. Returns whether it was open."""
        if key not in self._documents:
            return False
        del self._documents[key]
        self._order = [item for item in self._order if item != key]
        return True

    def close_all(self) -> None:
        self._documents.clear()
        self._order.clear()

    # --- asking ---------------------------------------------------------
    def set_ask(self, ask: Callable[[str], str] | None) -> None:
        """Use the caller's own assistant for :meth:`ask_assistant`.

        The window hands its grounded assistant in, so a document can be discussed
        with the same knowledge base the chat uses -- never a second AI.
        """
        self._ask = ask

    def pages_for(self, key: str, question: str, *, limit: int = MAX_PAGES_PER_REQUEST) -> tuple[int, ...]:
        """The pages the service would attach for ``question`` (deterministic)."""
        opened = self._documents.get(key)
        if opened is None:
            raise DocsStudioError(f"No document is open under {key!r}.")
        return select_pages(opened.document, question, limit=limit)

    def ask(
        self,
        key: str,
        question: str,
        *,
        pages: tuple[int, ...] | None = None,
        max_pages: int = MAX_PAGES_PER_REQUEST,
    ) -> DocAnswer:
        """Answer ``question`` about the open document ``key`` with the vision model."""
        opened = self._documents.get(key)
        if opened is None:
            return DocAnswer(
                ok=False, question=question, text="", message=f"No document is open under {key!r}."
            )
        if not question.strip():
            return DocAnswer(
                ok=False, question=question, text="", filename=opened.filename,
                message="Ask a question about the document.",
            )
        document = opened.document
        chosen = pages if pages is not None else select_pages(document, question, limit=max_pages)
        messages = build_vision_messages(
            document, question, pages=chosen, system_prompt=SYSTEM_PROMPT, max_pages=max_pages
        )
        try:
            text = self._client.chat(messages)
        except DocsModelUnavailable as error:
            return DocAnswer(
                ok=False, question=question, text="", filename=opened.filename,
                pages_used=tuple(chosen), message=str(error),
            )
        text = (text or "").strip() or DOCS_EMPTY
        return DocAnswer(
            ok=True,
            question=question,
            text=text,
            filename=opened.filename,
            pages_used=tuple(chosen),
        )

    def read(
        self,
        key: str,
        *,
        pages: tuple[int, ...] | None = None,
        batch: int = MAX_PAGES_PER_REQUEST,
        progress: Callable[[str], None] | None = None,
    ) -> DocReading:
        """Transcribe the open document's vision pages with the vision model.

        This is what puts a **scanned** document's *contents* in the window: a page
        with no text layer is transcribed (not answered about), in bounded batches,
        so the user can read the document before asking anything. A page with a real
        text layer already contributes its text, so it is not transcribed again.
        """
        opened = self._documents.get(key)
        if opened is None:
            return DocReading(ok=False, text="", message=f"No document is open under {key!r}.")
        document = opened.document
        wanted = tuple(pages) if pages is not None else document.vision_pages
        # Only pages that really need the vision model are transcribed: a page with
        # a text layer already contributes its text, so re-reading it would only add
        # cost and risk disagreeing with the text the window already shows.
        ordered: list[int] = []
        for number in wanted:
            page = document.page(number)
            if page is not None and page.image_path and number not in ordered:
                ordered.append(number)
        if not ordered:
            return DocReading(
                ok=True, text="", filename=opened.filename, pages_read=(),
                message=(
                    "This document has a text layer; its contents are shown as text."
                    if not document.vision_pages
                    else "No rendered page images are available to read."
                ),
            )
        pieces: list[str] = []
        read: list[int] = []
        for group in batch_pages(ordered, limit=max(1, batch)):
            if progress is not None:
                span = f"{group[0]}–{group[-1]}" if len(group) > 1 else str(group[0])
                progress(f"Reading page(s) {span}…")
            messages = build_vision_messages(
                document,
                TRANSCRIBE_QUESTION,
                pages=group,
                system_prompt=SYSTEM_PROMPT,
                max_pages=batch,
            )
            try:
                text = self._client.chat(messages)
            except DocsModelUnavailable as error:
                return DocReading(
                    ok=False, text="", filename=opened.filename,
                    pages_read=tuple(read), message=str(error),
                )
            text = (text or "").strip()
            if not text:
                continue
            label = f"page {group[0]}" if len(group) == 1 else f"pages {group[0]}–{group[-1]}"
            pieces.append(f"**{label}**\n\n{text}")
            read.extend(group)
        if not pieces:
            result = DocReading(
                ok=True, text="", filename=opened.filename, pages_read=(),
                message="The model returned no readable text for these page(s).",
            )
            opened.reading = result
            return result
        result = DocReading(
            ok=True, text="\n\n".join(pieces), filename=opened.filename,
            pages_read=tuple(read),
        )
        opened.reading = result
        return result

    def ask_assistant(self, question: str) -> str:
        """Answer with the caller's own assistant, when one was supplied.

        This is the *grounded* path: the question goes to the project's assistant
        with its citations, so a document can also be discussed against the
        knowledge base. It is deliberately separate from :meth:`ask`.
        """
        if self._ask is None:
            raise DocsStudioError(
                "No assistant is available in this Studio. Open it from the chat "
                "window, or use the vision model instead."
            )
        return self._ask(question)

    @property
    def grounded_available(self) -> bool:
        """True when this Studio was given the project's own assistant."""
        return self._ask is not None

    def ask_grounded(self, key: str, question: str) -> DocAnswer:
        """Answer ``question`` with the project's own cited assistant.

        The vision model reads the document; this path reads the project's
        knowledge base. Both are real answers, and the header says which one the
        reader is looking at, so a cited answer is never mistaken for the local
        model's reading (or the reverse).
        """
        opened = self._documents.get(key)
        if opened is None:
            return DocAnswer(
                ok=False, question=question, text="",
                message=f"No document is open under {key!r}.", header=GROUNDED_HEADER,
            )
        if not question.strip():
            return DocAnswer(
                ok=False, question=question, text="", filename=opened.filename,
                message="Ask a question about the document.", header=GROUNDED_HEADER,
            )
        try:
            text = self.ask_assistant(question).strip()
        except DocsStudioError as error:
            return DocAnswer(
                ok=False, question=question, text="", filename=opened.filename,
                message=str(error), header=GROUNDED_HEADER,
            )
        if not text:
            return DocAnswer(
                ok=False, question=question, text="", filename=opened.filename,
                message="The grounded assistant returned no text.", header=GROUNDED_HEADER,
            )
        return DocAnswer(
            ok=True, question=question, text=text, filename=opened.filename,
            header=GROUNDED_HEADER,
        )

    def summarize(self, key: str) -> DocAnswer:
        """Summarise the open document with the local vision model."""
        answer = self.ask(key, SUMMARY_QUESTION)
        return replace(answer, question=SUMMARY_QUESTION, header=SUMMARY_HEADER)

    # --- model ----------------------------------------------------------
    def model_status(self) -> DocsModelStatus:
        """An honest status of the local vision model."""
        return docs_model_status(root=self.model_root, client=self._client)

    def model_names(self) -> tuple[str, ...]:
        return spec_names()

    def model_summaries(self) -> tuple[tuple[str, str, float, str], ...]:
        return spec_summaries()

    def model_dir(self) -> Path:
        return docs_models_dir() if self.model_root is None else Path(self.model_root)

    def download_model(self, spec_key: str = "", *, approved: bool = False, progress: Any = None) -> tuple[Path, Path]:
        """Fetch a vision model's weights and projector (governed by the gates)."""
        return download_model(
            spec_key or DEFAULT_DOCS_MODEL,
            root=self.model_root,
            approved=approved,
            progress=progress,
        )

    # --- text -----------------------------------------------------------
    def document_text(self, key: str) -> str:
        """The document's readable text: its text layer, then any transcription.

        A scanned page has no text layer, so once the vision model has read it the
        transcription is appended -- otherwise "save the extracted text" would save
        an empty file for exactly the documents that need the model.
        """
        opened = self._documents.get(key)
        if opened is None:
            raise DocsStudioError(f"No document is open under {key!r}.")
        parts: list[str] = []
        if opened.document.text.strip():
            parts.append(opened.document.text)
        reading = opened.reading
        if reading is not None and reading.ok and reading.text.strip():
            parts.append(reading.text)
        return "\n\n".join(parts)

    def save_text(self, key: str, target: str | Path) -> Path:
        """Write a document's extracted text to ``target`` (a UTF-8 .txt file)."""
        text = self.document_text(key)
        path = Path(target)
        try:
            path.write_text(text, encoding="utf-8")
        except OSError as error:
            raise DocsStudioError(f"Could not write {path}: {error}") from error
        return path


#: The formats the Studio accepts, for a file picker. Built from one list so the
#: picker and the loader can never disagree.
def picker_filetypes() -> tuple[tuple[str, str], ...]:
    """Tk ``filetypes`` tuples built from the supported list, no new dependency."""
    documents = " ".join(f"*{suffix}" for suffix in SUPPORTED_SUFFIXES)
    return (
        ("Documents", documents),
        ("Text", "*.txt *.md *.markdown"),
        ("Word", "*.docx *.docm"),
        ("PDF", "*.pdf"),
        ("Images", "*.png *.jpg *.jpeg *.webp *.bmp *.tif *.tiff"),
        ("Data", "*.csv *.tsv *.json *.jsonl *.ndjson"),
        ("All files", "*.*"),
    )


__all__ = [
    "DOCS_EMPTY",
    "SYSTEM_PROMPT",
    "DocAnswer",
    "DocReading",
    "DocsStudioService",
    "OpenDocument",
    "picker_filetypes",
]
