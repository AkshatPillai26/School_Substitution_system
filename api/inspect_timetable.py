import pdfplumber
from tkinter import Tk, filedialog

root = Tk()
root.withdraw()
pdf_path = filedialog.askopenfilename(
    title="Select timetable PDF",
    filetypes=[("PDF files", "*.pdf")]
)

if not pdf_path:
    print("No file selected.")
    raise SystemExit

with pdfplumber.open(pdf_path) as pdf:
    for i, page in enumerate(pdf.pages):
        print(f"\n--- PAGE {i + 1} ---")
        print(page.extract_text(layout=True) or "No text extracted")