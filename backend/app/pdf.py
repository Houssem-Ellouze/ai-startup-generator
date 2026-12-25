from io import BytesIO
from xml.sax.saxutils import escape

from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate


def build_pdf(title: str, sections: list[tuple[str, dict]]) -> bytes:
    styles, out, story = getSampleStyleSheet(), BytesIO(), []

    def add(text, style="BodyText"):
        story.append(Paragraph(escape(str(text)), styles[style]))

    def walk(value):
        if isinstance(value, dict):
            for k, v in value.items():
                add(k.replace("_", " ").capitalize(), "Heading3")
                walk(v)
        elif isinstance(value, list):
            for v in value:
                walk(v)
        else:
            add(value)

    add(title, "Title")
    for name, content in sections:
        add(name, "Heading2")
        walk(content)
    SimpleDocTemplate(out).build(story)
    return out.getvalue()
