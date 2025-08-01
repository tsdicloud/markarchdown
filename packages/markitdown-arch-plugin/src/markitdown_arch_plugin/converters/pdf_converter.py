import io
import sys
import os
from pathlib import Path
from typing import BinaryIO, Any, Optional
import re
import argparse

from markitdown import (
    MarkItDown,
    DocumentConverter,
    DocumentConverterResult,
    StreamInfo,
    MissingDependencyException,
)

MISSING_DEPENDENCY_MESSAGE = """{converter} recognized the input as a potential {extension} file, but the dependencies needed to read {extension} files have not been installed. To resolve this error, include the optional dependency [{feature}] or [all] when installing MarkArchDown. For example:

* pip install markarchdown[{feature}]
* pip install markarchdown[all]
* pip install markarchdown[{feature}, ...]
* etc."""

# Try loading optional (but in this case, required) dependencies
# Save reporting of any exceptions for later
_dependency_exc_info = None
try:
    import pymupdf
    import pymupdf4llm
except ImportError:
    # Preserve the error and stack trace for later
    _dependency_exc_info = sys.exc_info()


ACCEPTED_MIME_TYPE_PREFIXES = [
    "application/pdf",
    "application/x-pdf",
]

ACCEPTED_FILE_EXTENSIONS = [".pdf"]

class PyMuPdfConverter(DocumentConverter):
    """
    Converts PDFs to Markdown using PyMuPDF.
    """

    def accepts(
        self,
        file_stream: BinaryIO,
        stream_info: StreamInfo,
        **kwargs: Any,
    ) -> bool:
        mimetype = (stream_info.mimetype or "").lower()
        extension = (stream_info.extension or "").lower()

        if extension in ACCEPTED_FILE_EXTENSIONS:
            return True

        for prefix in ACCEPTED_MIME_TYPE_PREFIXES:
            if mimetype.startswith(prefix):
                return True

        return False

    def _convert_to_points(self, value: str, page_height: float) -> float:
        """
        Converts a measurement string (e.g., "1cm", "10px", "0.5in", "50%") to points.
        """
        if value.endswith("px"):
            return float(value[:-2])
        elif value.endswith("cm"):
            return float(value[:-2]) * 28.3465  # 1 cm = 28.3465 points
        elif value.endswith("in"):
            return float(value[:-2]) * 72      # 1 inch = 72 points
        elif value.endswith("%"):
            return float(value[:-1]) / 100 * page_height
        else:
            # Assume pixels if no unit is specified
            return float(value)

    def _image_dir(self, custom_output_dir: str, default_dir: str) -> Path:
        """
        Compute and prepare location for image extraction
        """
        output_dir = None
        if custom_output_dir:
            output_dir = Path(custom_output_dir) / "img"
        else:
            source_path = Path(default_dir)
            output_dir = source_path.parent / "img"
        
        if output_dir:
            output_dir.mkdir(parents=True, exist_ok=True)

        return output_dir


    def convert(
        self,
        file_stream: BinaryIO,
        stream_info: StreamInfo,
        **kwargs: Any,
    ) -> DocumentConverterResult:
        # Check the dependencies
        if _dependency_exc_info is not None:
            raise MissingDependencyException(
                MISSING_DEPENDENCY_MESSAGE.format(
                    converter=type(self).__name__,
                    extension=".pdf",
                    feature="pdf",
                )
            ) from _dependency_exc_info[
                1
            ].with_traceback(  # type: ignore[union-attr]
                _dependency_exc_info[2]
            )

        assert isinstance(file_stream, io.IOBase)  # for mypy

        #if "bbox_start" in kwargs:
        #    to_markdown_kwargs["bbox_start"] = kwargs["bbox_start"]
        #if "bbox_end" in kwargs:
        #    to_markdown_kwargs["bbox_end"] = kwargs["bbox_end"]

        mpdf_images_path = kwargs.get("imagepath", "/tmp")

        with pymupdf.open(stream=file_stream.read(), filetype="pdf") as mpdfdoc:
            markdown_content = pymupdf4llm.to_markdown(doc=mpdfdoc,
                                                        filename="./test",
                                                        write_images=True,
                                                        image_path=mpdf_images_path)
        result = DocumentConverterResult(markdown=markdown_content)
        return result

if __name__ == "main":
    parser = argparse.ArgumentParser(prog=__package__,
                                 description="Convert a PDF file to Markdown using PyMuPDF plugin.")
    parser.add_argument("pdf_path", type=str, help="Path to the PDF file to convert.")
    args = parser.parse_args()

    pdf_path = Path(args.pdf_path)
    if not pdf_path.is_file():
        print(f"Error: File not found at {pdf_path}", file=sys.stderr)
        sys.exit(1)

    converter = PyMuPdfConverter()

    # Create a dummy StreamInfo for the conversion
    stream_info = StreamInfo(
        filename=pdf_path.name,
        extension=pdf_path.suffix,
        mimetype="application/pdf"
    )

    try:
        with open(pdf_path, "rb") as f:
            result = converter.convert(f, stream_info)
            print(result.markdown)
    except MissingDependencyException as e:
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)
    except Exception as e:
        print(f"An unexpected error occurred: {e}", file=sys.stderr)
        sys.exit(1)