import re
from pathlib import Path
from collections import Counter
import pdfplumber
import pymupdf
import pytesseract
from PIL import Image

class ResumeParsingError(Exception):
    pass


class UnsupportedFileTypeError(ResumeParsingError):
    pass


class EmptyDocumentError(ResumeParsingError):
    pass


def normalize_line(line):
    #removing unnecessary spaces

    line = line.replace("\u00a0", " ")
    line = re.sub(r"[ \t]+", " ", line)

    return line.strip(" |")



def remove_repeated_headers_footers(pages):
    #Remove repeated lines from the top and bottom of pages

    if len(pages) < 2:
        return pages

    edge_lines = []

    for page in pages:

        lines = [
            normalize_line(line)
            for line in page.splitlines()
            if normalize_line(line)
        ]

        if lines:
            edge_lines.extend([lines[0], lines[-1]])

    threshold = max(2, int(len(pages) * 0.5 + 0.5))

    repeated = {
        line
        for line, count in Counter(edge_lines).items()
        if count >= threshold and len(line) <= 120
    }

    cleaned_pages = []

    for page in pages:

        lines = page.splitlines()
        cleaned_lines = []

        for index, line in enumerate(lines):

            normal = normalize_line(line)

            if (
                normal in repeated
                and (index <= 1 or index >= len(lines) - 2)
            ):
                continue

            cleaned_lines.append(line)

        cleaned_pages.append("\n".join(cleaned_lines))

    return cleaned_pages




def clean_resume_text(text):
    #clean extracted resume text

    if not text:
        return ""

    # normalizing the special characters
    text = text.replace("\u00a0", " ")
    text = text.replace("\uf0b7", "•")

    # normalizing the line endings
    text = text.replace("\r\n", "\n")
    text = text.replace("\r", "\n")

    # joining words separated by hyphen
    text = re.sub(r"(?<=\w)-\n(?=\w)", "", text)

    cleaned_lines = []

    for line in text.split("\n"):

        line = normalize_line(line)

        #removing blank lines
        if not line:

            if cleaned_lines and cleaned_lines[-1] != "":
                cleaned_lines.append("")

            continue

        #removing standalone page numbers
        if re.fullmatch(
            r"(page\s*)?\d+(\s*of\s*\d+)?",
            line,
            re.IGNORECASE
        ):
            continue

        #removing standalone document titles
        if re.fullmatch(
            r"(curriculum vitae|resume|résumé)",
            line,
            re.IGNORECASE
        ):
            continue

        cleaned_lines.append(line)

    text = "\n".join(cleaned_lines)

    #removing excessive blank lines
    text = re.sub(r"\n{3,}", "\n\n", text)

    return text.strip()



def clean_pages(pages):
    #Clean extracted text from all pages

    pages = remove_repeated_headers_footers(pages)

    return [
        clean_resume_text(page)
        for page in pages
    ]

def extract_with_pdfplumber(pdf_path):

    page_texts = []
    tables = []

    with pdfplumber.open(pdf_path) as pdf:

        metadata = pdf.metadata or {}

        for page_number, page in enumerate(pdf.pages, start=1):

            #extract text
            text = page.extract_text(
                layout=True,
                x_tolerance=2,
                y_tolerance=3
            ) or ""

            page_texts.append(text)

            #extract tables
            page_tables = page.extract_tables() or []

            for table_number, table in enumerate(
                page_tables,
                start=1
            ):

                rows = [
                    [
                        str(cell).strip()
                        if cell is not None else ""
                        for cell in row
                    ]
                    for row in table if row
                ]

                if rows:

                    tables.append({
                        "page": page_number,
                        "table_number": table_number,
                        "rows": rows
                    })

    return page_texts, tables, metadata




def extract_with_pymupdf(pdf_path):
    #Fallback PDF text extraction

    page_texts = []

    with pymupdf.open(pdf_path) as pdf:

        metadata = pdf.metadata or {}

        for page in pdf:

            blocks = page.get_text(
                "blocks",
                sort=True
            )

            text = "\n".join(
                block[4].strip()
                for block in blocks
                if len(block) > 4 and block[4].strip()
            )

            page_texts.append(text)

    return page_texts, metadata

def extract_with_ocr(pdf_path):
    
    page_texts = []

    try:

        with pymupdf.open(pdf_path) as pdf:

            for page in pdf:

                # Convert PDF page into a high-resolution image
                pix = page.get_pixmap(
                    #matrix=pymupdf.Matrix(3, 3),
                    dpi = 400,
                    alpha=False
                )

                # Convert image into PIL format
                image = Image.frombytes(
                    "RGB",
                    [pix.width, pix.height],
                    pix.samples
                )

                # Perform OCR
                text = pytesseract.image_to_string(
                    image,
                    lang="eng",
                    config = "--oem 3 --psm 3"
                    #config="--psm 6"
                )

                page_texts.append(text)

        return page_texts

    except Exception as error:

        raise ResumeParsingError(
            f"OCR extraction failed: {error}"
        ) from error



def parse_pdf(file_path):
    # Extract and clean text-based or scanned PDF resumes

    path = Path(file_path)

    if not path.is_file():
        raise ResumeParsingError(
            f"File does not exist: {file_path}"
        )

    # Check file extension
    if path.suffix.lower() != ".pdf":
        raise UnsupportedFileTypeError(
            "Only PDF files are supported."
        )

    tables = []
    metadata = {}

    # Primary extraction using pdfplumber
    try:
        page_texts, tables, metadata = extract_with_pdfplumber(
            str(path)
        )

        extraction_method = "pdfplumber"

    except Exception:

        # Fallback extraction using PyMuPDF
        try:
            page_texts, metadata = extract_with_pymupdf(
                str(path)
            )

            tables = []
            extraction_method = "pymupdf_fallback"

        except Exception as error:
            raise ResumeParsingError(
                f"PDF extraction failed: {error}"
            ) from error

    # Check whether individual pages need OCR
    ocr_used = False

    if any(not text.strip() for text in page_texts):

        try:
            ocr_page_texts = extract_with_ocr(str(path))

            if len(ocr_page_texts) != len(page_texts):
                raise ResumeParsingError(
                    "OCR page count does not match PDF page count."
                )

            # Use OCR only for pages where normal extraction failed
            for index, text in enumerate(page_texts):

                if not text.strip() and ocr_page_texts[index].strip():

                    page_texts[index] = ocr_page_texts[index]
                    ocr_used = True

            if ocr_used:
                tables = []
                extraction_method = "mixed_ocr"

        except Exception as error:
            raise ResumeParsingError(
                f"OCR processing failed: {error}"
            ) from error

    # Clean extracted pages
    cleaned_pages = clean_pages(page_texts)

    # Combine all pages
    full_text = "\n\n".join(
        page for page in cleaned_pages if page
    ).strip()

    # Validate extracted text
    if not full_text:
        raise EmptyDocumentError(
            "No readable text found. "
            "The PDF may be image-based or damaged. "
            "OCR could not extract readable text."
        )

    # Prepare parser output
    result = {

        "text": full_text,

        "pages": [
            {
                "page_number": index + 1,
                "text": page
            }
            for index, page in enumerate(cleaned_pages)
        ],

        "tables": tables,

        "metadata": {

            "filename": path.name,

            "page_count": len(page_texts),

            "title": metadata.get("title"),

            "author": metadata.get("author"),

            "extraction_method": extraction_method,

            "is_scanned_or_ocr_used": ocr_used
        },

        "warnings": []
    }

    return result




def parse_resume(file_path):

    extension = Path(file_path).suffix.lower()

    if extension == ".pdf":

        return parse_pdf(file_path)

    raise UnsupportedFileTypeError(
        "This parser currently supports PDF files only."
    )



if __name__ == "__main__":

    resume_path = input("Enter the Resume path: ").strip().strip('"')
    try:

        result = parse_resume(resume_path)

        print("\n========== PARSING SUCCESSFUL ==========")

        print("\nEXTRACTED RESUME TEXT:\n")

        print(result["text"])

        print("\n========== METADATA ==========")

        print(result["metadata"])

        print("\n========== EXTRACTED TABLES ==========")

        print(result["tables"])

    except ResumeParsingError as error:

        print("\nPARSING FAILED:")
        print(error)
