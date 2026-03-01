"""
Output generation — Word .docx and JSON.
Minor improvements: explicit str() casts, log messages.
"""
import json
from docx import Document
from utils.logger import get_logger

logger = get_logger("core.output")


def minutes_to_docx(minutes: dict, out_path: str):
    """Generate a Word document from the structured minutes dict."""
    logger.info(f"Generating Word document at {out_path}...")
    doc = Document()

    date_val = minutes.get('date', 'Unknown Date')
    header = f"Meeting Minutes — {date_val}"
    doc.add_heading(header, level=1)

    start = minutes.get('start_time', 'N/A')
    end = minutes.get('end_time', 'N/A')
    doc.add_paragraph(f"Start: {start}   End: {end}")

    attendees = minutes.get('attendees', [])
    if attendees:
        doc.add_heading("Attendees", level=2)
        for a in attendees:
            doc.add_paragraph(str(a), style='List Bullet')

    agenda = minutes.get('agenda', [])
    if agenda:
        doc.add_heading("Agenda", level=2)
        for item in agenda:
            doc.add_paragraph(f"- {item}")

    summary = minutes.get('summary', '')
    if summary:
        doc.add_heading("Summary", level=2)
        doc.add_paragraph(str(summary))

    decisions = minutes.get('decisions', [])
    if decisions:
        doc.add_heading("Decisions", level=2)
        for d in decisions:
            doc.add_paragraph(f"- {d}")

    items = minutes.get('action_items', [])
    if items:
        doc.add_heading("Action Items", level=2)
        table = doc.add_table(rows=1, cols=3)
        table.style = 'Table Grid'
        hdr_cells = table.rows[0].cells
        hdr_cells[0].text = 'Task'
        hdr_cells[1].text = 'Owner'
        hdr_cells[2].text = 'Due Date'

        for it in items:
            row_cells = table.add_row().cells
            row_cells[0].text = str(it.get('task', ''))
            row_cells[1].text = str(it.get('owner', ''))
            row_cells[2].text = str(it.get('due_date', ''))

    doc.save(out_path)
    logger.info(f"Word document saved successfully: {out_path}")


def save_json(data: dict, out_path: str):
    """Save the minutes dict as a formatted JSON file."""
    logger.info(f"Saving JSON artifact to {out_path}...")
    with open(out_path, 'w', encoding='utf-8') as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
    logger.info(f"JSON saved: {out_path}")
