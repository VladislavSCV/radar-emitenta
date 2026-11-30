from pathlib import Path

pdf = Path("/mnt/c/Users/vs/Downloads/Telegram Desktop/3 этап_25.11.pdf")
print("exists", pdf.exists())
print("path", pdf)

try:
    import pdfplumber
except ImportError:
    pdfplumber = None

if pdfplumber:
    with pdfplumber.open(pdf) as doc:
        print("pages", len(doc.pages))
        for i, page in enumerate(doc.pages, 1):
            print(f"\n===== PAGE {i} =====\n")
            print(page.extract_text() or "")
else:
    from pypdf import PdfReader
    r = PdfReader(str(pdf))
    print("pages", len(r.pages))
    for i, page in enumerate(r.pages, 1):
        print(f"\n===== PAGE {i} =====\n")
        print(page.extract_text() or "")
