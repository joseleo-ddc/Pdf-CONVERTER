# Pdf CONVERTER

Offline PDF to Markdown converter for Windows using Python and `pypdf`.

Features:
- Runs locally (no internet needed while converting).
- Simple UI with PDF input, Browse button, and Convert button.
- Drag and drop PDF support when `tkinterdnd2` is installed.
- Converts `manual.pdf` in this folder to `manual.md` by default.
- Saves converted Markdown files to your Downloads folder.

## Setup

1. Install Python 3.10+.
2. Install dependencies:

	`pip install pypdf tkinterdnd2`

	Note: drag and drop is optional. If `tkinterdnd2` is not installed, Browse still works.

## Run

From this folder:

`python pdf_to_md_ui.py`

## Default behavior

- The app starts with `manual.pdf` prefilled if that file exists in this folder.
- Output is saved as `manual.md` (or matching input name) in your Downloads folder.

## Privacy

This app processes files entirely on your local machine.
