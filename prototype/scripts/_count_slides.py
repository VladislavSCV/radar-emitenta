import zipfile
from pathlib import Path

path = Path("docs/radar_emitenta_demo.pptx")
z = zipfile.ZipFile(path)
slides = [
    n
    for n in z.namelist()
    if n.startswith("ppt/slides/slide") and n.endswith(".xml")
]
print("slides", len(slides))
print("bytes", path.stat().st_size)
