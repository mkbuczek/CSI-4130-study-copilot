import sys
from pptx import Presentation
from pptx.enum.shapes import MSO_SHAPE_TYPE

# collect text lines from a shape, including groups and tables
def _shape_text(shape) -> list[str]:
    lines = []
    if shape.shape_type == MSO_SHAPE_TYPE.GROUP:
        for child in shape.shapes:
            lines.extend(_shape_text(child))
    elif shape.has_text_frame:
        for paragraph in shape.text_frame.paragraphs:
            text = "".join(run.text for run in paragraph.runs).strip()
            if text:
                lines.append(text)
    elif getattr(shape, "has_table", False) and shape.has_table:
        for row in shape.table.rows:
            lines.append(" | ".join(cell.text.strip() for cell in row.cells))
    return lines

# return one dict per slide: slide_number, title, text, notes
def extract_pptx(path: str) -> list[dict]:
    prs = Presentation(path)
    slides = []
    for i, slide in enumerate(prs.slides, start=1):
        title_shape = slide.shapes.title
        title = title_shape.text.strip() if title_shape is not None else ""

        lines = []
        for shape in slide.shapes:
            lines.extend(_shape_text(shape))

        notes = ""
        if slide.has_notes_slide and slide.notes_slide.notes_text_frame is not None:
            notes = slide.notes_slide.notes_text_frame.text.strip()

        slides.append({
            "slide_number": i,
            "title": title,
            "text": "\n".join(lines),
            "notes": notes,
        })
    return slides

if __name__ == "__main__":
    for s in extract_pptx(sys.argv[1]):
        print(f"--- Slide {s['slide_number']}: {s['title']} ---")
        print(s["text"])
        if s["notes"]:
            print(f"[notes] {s['notes']}")