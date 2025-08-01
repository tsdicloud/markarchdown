import base64
import urllib.request
from urllib.parse import urlparse
import logging
import mimetypes
import re
import os
from io import BytesIO
from typing import Any, BinaryIO, Match
from openai import OpenAI


from markitdown import (
    MarkItDown,
    DocumentConverter,
    DocumentConverterResult,
    StreamInfo,
    MissingDependencyException,
)

logger = logging.getLogger(__name__)

# Regex to find image references: ![alt-text](image-path)
# Group 1: Full match
# Group 2: Alt text
# Group 3: Image path
IMAGE_REGEX = re.compile(r"!\[(.*?)\]\((.*?)\)")

class ImageDescriptionsConverter(DocumentConverter):
    """
    A converter that adapts another converter, finds image references in the
    generated markdown, adds LLM-generated descriptions as footnotes.
    """

    def __init__(self, adapted: DocumentConverter):
        self._adapted = adapted
        self._processed_count = 0

    def accepts(
        self,
        file_stream: BinaryIO,
        stream_info: StreamInfo,
        **kwargs: Any,
    ) -> bool:
        if self._adapted:
            return self._adapted.accepts(file_stream, stream_info, **kwargs)

        return False

    def _llm_describe_image(self,
                            image_ref: Match,
                            model: str,
                            prompt: str):
        """
        Try to load the referened image and ask a multimodel, OpenAI API compatible LLM
        to describe it.

        Put the description as a footnote close to the current image to allow for complex
        formatted markdown descriptions with sectionmarks, emphasizes etc.
        """
        caption = image_ref.group(1)
        img_url = image_ref.group(2)

        llm_url = os.getenv("MARKARCHDOWN_LLM_URL")
        llm_api_key = os.getenv("MARKARCHDOWN_LLM_API_KEY")

        img_data = None
        try:
            parsed_url = urlparse(img_url)
            if parsed_url.scheme == 'data':
                # this is already an "inlined" image - pass it on to LLM
                img_data = img_url
            else:
                img_data = None
                with urllib.request.urlopen(img_url) as response:
                    image_content = response.read()               
        except:
            # not a valid url, so try local
            img_data = None
            with open(img_url, "rb") as localfile:
                image_content = localfile.read()
        
        if not img_data:
            # transform image content into a data url   
            base64_image = base64.b64encode(image_content).decode("utf-8")
            content_type, _ = mimetypes.guess_type(img_url)
            if not content_type:
                content_type = "application/octet-stream"    
            img_data = f"data:{content_type};base64,{base64_image}"

        # Prepare the OpenAI API request
        messages = [
        {
            "role": "user",
            "content": [
                {"type": "text", "text": prompt},
                {
                    "type": "image_url",
                    "image_url": {
                        "url": img_data,
                    },
                },
            ],
        }]

        # Call the OpenAI API
        client = OpenAI(base_url=llm_url, api_key=llm_api_key)
        response = client.chat.completions.create(model=model, messages=messages)
        description = response.choices[0].message.content.replace('\n', '\n\t')
        
        return f"![{caption}[^i_{self._processed_count}]]({img_url})\n\n[^i_{self._processed_count}]: {description}"



    def convert(
        self,
        file_stream: BinaryIO,
        stream_info: StreamInfo,
        **kwargs: Any,
    ) -> DocumentConverterResult:
        """
        Converts with adapted converter, finds image references in markdown, 
        and adds LLM-generated descriptions for them
        """
        document = self._adapted.convert(file_stream, stream_info,**kwargs)

        llm_img_prompt = kwargs.get("llm_prompt",
                            """
                            Write a detailed description of the image precise enough for an 
                            IT system or architecture specification. Stick to the given facts,
                            don't invent facts beyond the picture content.
                            """)
        llm_model = kwargs.get("llm_model", os.getenv("MARKARCHDOWN_LLM_MODEL"))


        self._processed_count = 0  # Reset counter
        result_with_img_descriptions = re.sub(IMAGE_REGEX, 
                        lambda match: self._llm_describe_image(match, model=llm_model, prompt=llm_img_prompt), document.markdown)
        return DocumentConverterResult(markdown=result_with_img_descriptions)
                    
