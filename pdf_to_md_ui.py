import re
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox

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


def build_app() -> tk.Tk:
    root = TkinterDnD.Tk() if TkinterDnD else tk.Tk()
    root.title("PDF to Markdown (Offline)")
    root.geometry("620x240")
    root.minsize(560, 220)

    script_dir = Path(__file__).resolve().parent
    default_pdf = script_dir / "manual.pdf"

    frame = tk.Frame(root, padx=14, pady=14)
    frame.pack(fill="both", expand=True)

    title = tk.Label(frame, text="PDF to Markdown", font=("Segoe UI", 15, "bold"))
    title.pack(anchor="w", pady=(0, 8))

    subtitle = tk.Label(
        frame,
        text="Works fully offline. Select a PDF and convert to Downloads folder.",
        font=("Segoe UI", 10),
    )
    subtitle.pack(anchor="w", pady=(0, 10))

    input_var = tk.StringVar(value=str(default_pdf if default_pdf.exists() else ""))
    status_var = tk.StringVar(value="Ready")

    entry = tk.Entry(frame, textvariable=input_var, font=("Segoe UI", 10))
    entry.pack(fill="x", pady=(0, 10))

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
