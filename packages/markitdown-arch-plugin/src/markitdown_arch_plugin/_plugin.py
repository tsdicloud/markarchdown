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
from converters import PyMuPdfConverter, ImageDescriptionsConverter

__plugin_interface_version__ = 1

def register_converters(markitdown: MarkItDown, **kwargs):
    """
    Called during construction of MarkItDown instances to register converters provided by plugins.
    """
    markitdown.register_converter(ImageDescriptionsConverter(PyMuPdfConverter()), override=True)

