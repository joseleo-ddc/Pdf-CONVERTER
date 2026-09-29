import re
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox

import pymupdf as fitz
from pypdf import PdfReader

try:
    from tkinterdnd2 import DND_FILES, TkinterDnD
except Exception:
    TkinterDnD = None
    DND_FILES = None


def normalize_space(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def is_page_marker(line: str) -> bool:
    candidate = line.strip().lower()
    return bool(re.fullmatch(r"(?:page\s+)?\d+(?:\s*/\s*\d+)?", candidate))


def page_edge_lines(page_text: str) -> tuple[str, str]:
    lines = [ln.strip() for ln in page_text.splitlines() if ln.strip()]
    if not lines:
        return "", ""
    return lines[0], lines[-1]


def recurring_lines(candidates: list[str], page_count: int) -> set[str]:
    counts: dict[str, int] = {}
    for line in candidates:
        key = normalize_space(line)
        if not key:
            continue
        counts[key] = counts.get(key, 0) + 1

    threshold = max(2, int(page_count * 0.6))
    repeated = {
        line
        for line, count in counts.items()
        if count >= threshold and len(line) <= 120 and not is_page_marker(line)
    }
    return repeated


def strip_headers_footers(pages: list[str]) -> list[str]:
    first_lines: list[str] = []
    last_lines: list[str] = []

    for page in pages:
        first, last = page_edge_lines(page)
        first_lines.append(first)
        last_lines.append(last)

    repeated_first = recurring_lines(first_lines, len(pages))
    repeated_last = recurring_lines(last_lines, len(pages))

    cleaned_pages: list[str] = []
    for page in pages:
        lines = [ln.rstrip() for ln in page.splitlines()]

        while lines and not lines[0].strip():
            lines.pop(0)
        while lines and not lines[-1].strip():
            lines.pop()

        if lines and normalize_space(lines[0]) in repeated_first:
            lines.pop(0)
        if lines and normalize_space(lines[-1]) in repeated_last:
            lines.pop()

        lines = [ln for ln in lines if not is_page_marker(ln.strip())]
        cleaned_pages.append("\n".join(lines).strip())

    return cleaned_pages


def text_to_markdown(raw_text: str) -> str:
    lines = [ln.rstrip() for ln in raw_text.replace("\r\n", "\n").replace("\r", "\n").split("\n")]

    output: list[str] = []
    paragraph: list[str] = []

    def flush_paragraph() -> None:
        if paragraph:
            output.append(" ".join(part.strip() for part in paragraph if part.strip()))
            paragraph.clear()

    for line in lines:
        stripped = line.strip()

        if not stripped:
            flush_paragraph()
            if output and output[-1] != "":
                output.append("")
            continue

        if re.fullmatch(r"[-=]{3,}", stripped):
            flush_paragraph()
            continue

        if stripped.startswith(("- ", "* ", "+ ")):
            flush_paragraph()
            output.append(stripped)
            continue

        if re.fullmatch(r"[A-Z0-9][A-Z0-9\s\-:]{2,60}", stripped):
            flush_paragraph()
            output.append(f"## {stripped.title()}")
            output.append("")
            continue

        paragraph.append(stripped)

    flush_paragraph()

    compacted: list[str] = []
    for item in output:
        if item == "" and compacted and compacted[-1] == "":
            continue
        compacted.append(item)

    return "\n".join(compacted).strip() + "\n"


def pdf_to_markdown_text(pdf_path: Path) -> str:
    reader = PdfReader(str(pdf_path))
    pages = [(page.extract_text() or "") for page in reader.pages]
    cleaned_pages = strip_headers_footers(pages)
    joined = "\n\n".join(page for page in cleaned_pages if page.strip())
    return text_to_markdown(joined)


def downloads_folder() -> Path:
    return Path.home() / "Downloads"


def convert_pdf(input_pdf: Path) -> Path:
    if not input_pdf.exists():
        raise FileNotFoundError(f"PDF not found: {input_pdf}")

    md_text = pdf_to_markdown_text(input_pdf)
    out_path = downloads_folder() / f"{input_pdf.stem}.md"
    out_path.write_text(md_text, encoding="utf-8")
    return out_path


def convert_pdf_to_pages_jpg(input_pdf: Path) -> list[Path]:
    """Render every PDF page as a full-page JPG image."""
    if not input_pdf.exists():
        raise FileNotFoundError(f"PDF not found: {input_pdf}")

    out_dir = downloads_folder() / f"{input_pdf.stem}_pages"
    out_dir.mkdir(parents=True, exist_ok=True)

    out_paths: list[Path] = []
    with fitz.open(str(input_pdf)) as doc:
        for index, page in enumerate(doc, start=1):
            pixmap = page.get_pixmap(dpi=200)
            out_path = out_dir / f"{input_pdf.stem}_page{index:03d}.jpg"
            pixmap.save(str(out_path), jpg_quality=90)
            out_paths.append(out_path)

    return out_paths


def convert_pdf_extract_images(input_pdf: Path) -> list[Path]:
    """Extract only the embedded images from the PDF as individual JPG files."""
    if not input_pdf.exists():
        raise FileNotFoundError(f"PDF not found: {input_pdf}")

    reader = PdfReader(str(input_pdf))

    out_dir = downloads_folder() / f"{input_pdf.stem}_images"
    out_dir.mkdir(parents=True, exist_ok=True)

    out_paths: list[Path] = []
    count = 0
    for page in reader.pages:
        for image in page.images:
            count += 1
            out_path = out_dir / f"{input_pdf.stem}_img{count:03d}.jpg"
            pil_image = image.image
            if pil_image is None:
                continue
            if pil_image.mode not in ("RGB", "L"):
                pil_image = pil_image.convert("RGB")
            pil_image.save(str(out_path), "JPEG", quality=90)
            out_paths.append(out_path)

    if not out_paths:
        raise ValueError("No images were found inside the PDF.")

    return out_paths


def build_app() -> tk.Tk:
    root = TkinterDnD.Tk() if TkinterDnD else tk.Tk()
    root.title("PDF Converter (Offline)")
    root.geometry("620x340")
    root.minsize(560, 320)

    script_dir = Path(__file__).resolve().parent
    default_pdf = script_dir / "manual.pdf"

    frame = tk.Frame(root, padx=14, pady=14)
    frame.pack(fill="both", expand=True)

    title = tk.Label(frame, text="PDF Converter", font=("Segoe UI", 15, "bold"))
    title.pack(anchor="w", pady=(0, 8))

    subtitle = tk.Label(
        frame,
        text="Works fully offline. Select a PDF and convert to Downloads folder.",
        font=("Segoe UI", 10),
    )
    subtitle.pack(anchor="w", pady=(0, 10))

    input_var = tk.StringVar(value=str(default_pdf if default_pdf.exists() else ""))
    status_var = tk.StringVar(value="Ready")
    format_var = tk.StringVar(value="md")
    jpg_mode_var = tk.StringVar(value="pages")

    entry = tk.Entry(frame, textvariable=input_var, font=("Segoe UI", 10))
    entry.pack(fill="x", pady=(0, 10))

    format_row = tk.Frame(frame)
    format_row.pack(fill="x", pady=(0, 4))

    tk.Label(format_row, text="Formato de destino:", font=("Segoe UI", 10)).pack(side="left")

    jpg_options_row = tk.Frame(frame)

    def on_format_change() -> None:
        if format_var.get() == "jpg":
            jpg_options_row.pack(fill="x", pady=(0, 10), after=format_row)
        else:
            jpg_options_row.pack_forget()

    tk.Radiobutton(
        format_row,
        text="Markdown (.md)",
        variable=format_var,
        value="md",
        command=on_format_change,
        font=("Segoe UI", 10),
    ).pack(side="left", padx=(8, 0))

    tk.Radiobutton(
        format_row,
        text="Imagen (.jpg)",
        variable=format_var,
        value="jpg",
        command=on_format_change,
        font=("Segoe UI", 10),
    ).pack(side="left", padx=(8, 0))

    tk.Radiobutton(
        jpg_options_row,
        text="Convertir paginas enteras",
        variable=jpg_mode_var,
        value="pages",
        font=("Segoe UI", 9),
    ).pack(anchor="w")

    tk.Radiobutton(
        jpg_options_row,
        text="Extraer imagenes solamente",
        variable=jpg_mode_var,
        value="extract",
        font=("Segoe UI", 9),
    ).pack(anchor="w")

    button_row = tk.Frame(frame)
    button_row.pack(fill="x")

    def browse_file() -> None:
        selected = filedialog.askopenfilename(
            title="Select PDF",
            filetypes=[("PDF files", "*.pdf")],
        )
        if selected:
            input_var.set(selected)

    def do_convert() -> None:
        try:
            input_path = Path(input_var.get().strip().strip('"'))
            if not input_path.suffix.lower() == ".pdf":
                messagebox.showerror("Invalid file", "Please select a .pdf file.")
                return

            if format_var.get() == "jpg":
                if jpg_mode_var.get() == "extract":
                    out_paths = convert_pdf_extract_images(input_path)
                else:
                    out_paths = convert_pdf_to_pages_jpg(input_path)

                out_dir = out_paths[0].parent
                root.clipboard_clear()
                root.clipboard_append(str(out_dir))
                root.update_idletasks()
                status_var.set(f"Saved {len(out_paths)} image(s) to: {out_dir}")
                messagebox.showinfo(
                    "Done",
                    f"{len(out_paths)} imagen(es) guardadas en:\n{out_dir}\n\nRuta copiada al portapapeles.",
                )
            else:
                out_path = convert_pdf(input_path)
                root.clipboard_clear()
                root.clipboard_append(str(out_path))
                root.update_idletasks()
                status_var.set(f"Saved: {out_path}")
                messagebox.showinfo(
                    "Done",
                    f"Markdown saved to:\n{out_path}\n\nPath copied to clipboard.",
                )
        except Exception as exc:
            status_var.set("Conversion failed")
            messagebox.showerror("Error", str(exc))

    browse_btn = tk.Button(button_row, text="Browse PDF", command=browse_file, width=14)
    browse_btn.pack(side="left")

    convert_btn = tk.Button(button_row, text="Convert", command=do_convert, width=12)
    convert_btn.pack(side="left", padx=8)

    if TkinterDnD:
        hint = tk.Label(frame, text="Drag and drop a PDF onto the box below:", font=("Segoe UI", 10))
        hint.pack(anchor="w", pady=(14, 6))

        drop_box = tk.Label(
            frame,
            text="Drop PDF here",
            relief="groove",
            borderwidth=2,
            height=3,
            anchor="center",
            bg="#f2f2f2",
            font=("Segoe UI", 10),
        )
        drop_box.pack(fill="x")

        drop_box.drop_target_register(DND_FILES)

        def on_drop(event) -> None:
            raw = event.data.strip()
            if raw.startswith("{") and raw.endswith("}"):
                raw = raw[1:-1]
            dropped_path = Path(raw)
            if dropped_path.suffix.lower() == ".pdf":
                input_var.set(str(dropped_path))
                status_var.set("PDF selected from drag and drop")
            else:
                messagebox.showerror("Invalid file", "Please drop a .pdf file.")

        drop_box.dnd_bind("<<Drop>>", on_drop)
    else:
        no_dnd = tk.Label(
            frame,
            text="Tip: Install tkinterdnd2 to enable drag and drop.",
            font=("Segoe UI", 9),
            fg="#666666",
        )
        no_dnd.pack(anchor="w", pady=(14, 0))

    status = tk.Label(frame, textvariable=status_var, font=("Segoe UI", 9), fg="#333333")
    status.pack(anchor="w", pady=(14, 0))

    return root


def main() -> None:
    app = build_app()
    app.mainloop()


if __name__ == "__main__":
    main()
