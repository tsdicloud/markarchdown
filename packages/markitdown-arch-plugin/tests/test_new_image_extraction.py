import io
import os
import shutil
import tempfile
import logging
from pathlib import Path
import pytest

import pymupdf
from markitdown import DocumentConverterResult, StreamInfo
from markitdown_arch_plugin.converters import PyMuPdfConverter, ImageDescriptionsConverter

logger = logging.getLogger(__name__)

@pytest.fixture
def setup_teardown_pdf_and_dirs():
    converter = ImageDescriptionsConverter(PyMuPdfConverter())
    text_content = "Hello, PyMuPDF with image!"
    temp_pdf_path = "temp_test_file.pdf"
    default_img_dir = os.path.join(os.path.dirname(temp_pdf_path), "img")
    custom_img_dir = "custom_images_output"

    test_img_dir = Path(__file__).resolve().parent / "test_files"
    logger.debug(test_img_dir)
    
    # Create a dummy PDF with an image
    doc = pymupdf.open()
    page = doc.new_page()
    page.insert_text((10, 10), text_content)
    page.insert_image(page.rect, filename=test_img_dir / "plantex1.png")
    pdf_bytes = doc.tobytes()
    doc.close()

    yield converter, pdf_bytes, temp_pdf_path, default_img_dir, test_img_dir, text_content

    if os.path.exists(temp_pdf_path):
        os.remove(temp_pdf_path)
    if os.path.exists(default_img_dir):
        shutil.rmtree(default_img_dir)
    if os.path.exists(custom_img_dir):
        shutil.rmtree(custom_img_dir)



class TestImageDescription:

    def test_convert_with_image_extraction_default_dir(self, setup_teardown_pdf_and_dirs):
        converter, pdf_bytes, temp_pdf_path, default_img_dir, _, text_content = setup_teardown_pdf_and_dirs
        result = converter.convert(
            io.BytesIO(pdf_bytes), 
            StreamInfo(extension=".pdf", mimetype="application/pdf", local_path=temp_pdf_path)
        )
        logger.debug(result.markdown)
        assert isinstance(result, DocumentConverterResult)

