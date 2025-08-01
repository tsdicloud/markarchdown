import io
import tempfile
from pathlib import Path
from unittest.mock import MagicMock, ANY

import pymupdf as pymupdf
from markitdown import MarkItDown, DocumentConverterResult, StreamInfo
from markitdown_pymupdf_plugin._plugin import PyMuPdfConverter, register_converters

class TestPyMuPdfPlugin:
    def test_register_converters(self):
        """
        Check whether registration is called properly 
        """
        mock_markitdown = MagicMock(spec=MarkItDown)
        register_converters(mock_markitdown)
        mock_markitdown.register_converter.assert_called_once_with(
            ANY, override=True
        )
        assert isinstance(
            mock_markitdown.register_converter.call_args[0][0], PyMuPdfConverter
        )

    def test_accepts(self):
        """
        Test detection of situations where this converter applies
        """
        converter = PyMuPdfConverter()
        # Test with accepted extension
        assert converter.accepts(
            io.BytesIO(b""), StreamInfo(extension=".pdf", mimetype="application/pdf")
        )
        # Test with accepted mimetype
        assert converter.accepts(
            io.BytesIO(b""), StreamInfo(extension=".bin", mimetype="application/pdf")
        )
        # Test with unaccepted extension and mimetype
        assert not converter.accepts(
            io.BytesIO(b""), StreamInfo(extension=".txt", mimetype="text/plain")
        )

    def test_convert(self):
        """
        Test pure textual conversion to markdown
        """
        converter = PyMuPdfConverter()
        # Create a dummy PDF in memory for testing
        doc = pymupdf.open()
        page = doc.new_page()
        page.insert_text((10, 10), "Hello, PyMuPDF!")
        pdf_bytes = doc.tobytes()
        doc.close()

        result = converter.convert(
            io.BytesIO(pdf_bytes), StreamInfo(extension=".pdf", mimetype="application/pdf", local_path=None)
        )
        assert isinstance(result, DocumentConverterResult)
        assert "Hello, PyMuPDF!" in result.markdown


    def test_convert_to_points(self):
        converter = PyMuPdfConverter()
        page_height = 792.0  # Standard letter page height in points

        # Test pixels
        assert converter._convert_to_ypoints("100px", page_height) == 100.0
        assert converter._convert_to_ypoints("0px", page_height) == 0.0
        assert converter._convert_to_ypoints("72", page_height) == 72.0  # Default to pixels

        # Test centimeters
        assert abs(converter._convert_to_ypoints("1cm", page_height) - 28.3465) < 0.001
        assert abs(converter._convert_to_ypoints("2.54cm", page_height) - 72.0) < 0.001  # 1 inch in cm

        # Test inches
        assert converter._convert_to_ypoints("1in", page_height) == 72.0
        assert converter._convert_to_ypoints("0.5in", page_height) == 36.0

        # Test percentage
        assert converter._convert_to_ypoints("50%", page_height) == page_height * 0.5
        assert converter._convert_to_ypoints("100%", page_height) == page_height
        assert converter._convert_to_ypoints("0%", page_height) == 0.0
