"""Generate a PDF document containing the airline SQLite schema, ER diagram, and all table rows."""

from datetime import datetime
from pathlib import Path
import sqlite3
import sys

from reportlab.graphics import shapes
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfgen import canvas
from reportlab.platypus import (
    KeepTogether,
    PageBreak,
    Paragraph,
    Preformatted,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DB_PATH = PROJECT_ROOT / "data" / "airline.db"
SCHEMA_PATH = Path(__file__).resolve().parent / "schema.sql"
OUTPUT_PDF = PROJECT_ROOT / "docs" / "airline_schema_and_database.pdf"

# Consistent aviation-inspired color palette.
NAVY = colors.HexColor("#0F2D52")
ACCENT = colors.HexColor("#1D4ED8")
SLATE = colors.HexColor("#334155")
MUTED = colors.HexColor("#64748B")
BORDER = colors.HexColor("#CBD5E1")
STRIPE = colors.HexColor("#F8FAFC")
LIGHT_BLUE = colors.HexColor("#EFF6FF")
CODE_BG = colors.HexColor("#F1F5F9")
WHITE = colors.white

# Logical display order (parent tables first, then dependent tables).
TABLE_ORDER = [
    "airports",
    "employees",
    "pilots",
    "aircraft",
    "flights",
    "crew_assignments",
    "passengers",
    "bookings",
]

TABLE_DESCRIPTIONS = {
    "airports": "Airport master list (5 Indian airports including DEL and BOM).",
    "employees": "All airline staff: pilots, cabin crew, ground staff, and admin.",
    "pilots": "Pilot-specific credentials, rank, aircraft ratings, and flight hours.",
    "aircraft": "Fleet aircraft models, seating capacity, and operational status.",
    "flights": "Scheduled, departed, arrived, and cancelled dated flight instances.",
    "crew_assignments": "Maps captains, first officers, and cabin crew to specific flights.",
    "passengers": "Synthetic passenger directory (no real personal data).",
    "bookings": "Passenger reservations, seat numbers, class, status, and special requests.",
}

# Proportional column widths for each table (scaled to usable page width).
DATA_COL_WEIGHTS = {
    "airports": [0.14, 0.22, 0.64],
    "employees": [0.08, 0.17, 0.11, 0.08, 0.25, 0.14, 0.10, 0.07],
    "pilots": [0.13, 0.23, 0.20, 0.24, 0.20],
    "aircraft": [0.16, 0.34, 0.22, 0.28],
    "flights": [0.09, 0.09, 0.09, 0.09, 0.18, 0.18, 0.10, 0.18],
    "crew_assignments": [0.22, 0.22, 0.26, 0.30],
    "passengers": [0.11, 0.23, 0.14, 0.32, 0.20],
    "bookings": [0.09, 0.10, 0.09, 0.09, 0.12, 0.15, 0.36],
}


class NumberedCanvas(canvas.Canvas):
    """Canvas subclass that adds consistent running headers and 'Page X of Y' footers."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._saved_page_states = []

    def showPage(self):
        self._saved_page_states.append(dict(self.__dict__))
        self._startPage()

    def save(self):
        total_pages = len(self._saved_page_states)
        for state in self._saved_page_states:
            self.__dict__.update(state)
            self._draw_chrome(total_pages)
            super().showPage()
        super().save()

    def _draw_chrome(self, total_pages: int) -> None:
        width, height = landscape(A4)
        page_num = self._pageNumber

        # Top subtle accent bar on cover page; clean running header on inner pages.
        if page_num == 1:
            self.setFillColor(NAVY)
            self.rect(0, height - 6 * mm, width, 6 * mm, stroke=0, fill=1)
        else:
            self.setStrokeColor(BORDER)
            self.setLineWidth(0.5)
            self.line(14 * mm, height - 11 * mm, width - 14 * mm, height - 11 * mm)
            self.setFont("Helvetica-Bold", 7.5)
            self.setFillColor(NAVY)
            self.drawString(14 * mm, height - 9 * mm, "Airline RAG Prototype  |  SQLite Database Schema & Data")
            self.setFont("Helvetica", 7.5)
            self.setFillColor(MUTED)
            self.drawRightString(width - 14 * mm, height - 9 * mm, "data/airline.db")

        # Footer on every page.
        self.setStrokeColor(BORDER)
        self.setLineWidth(0.5)
        self.line(14 * mm, 11 * mm, width - 14 * mm, 11 * mm)
        self.setFont("Helvetica", 7.5)
        self.setFillColor(MUTED)
        self.drawString(14 * mm, 7.2 * mm, "Generated from SQLite (synthetic seed data — no real PII)")
        self.drawRightString(width - 14 * mm, 7.2 * mm, f"Page {page_num} of {total_pages}")


def build_er_diagram(usable_width: float) -> shapes.Drawing:
    """Create a clean vector ER diagram showing all 8 tables and foreign-key links."""
    dw = usable_width
    dh = 74 * mm
    d = shapes.Drawing(dw, dh)

    # Subtle diagram background panel.
    d.add(
        shapes.Rect(
            0, 0, dw, dh,
            rx=4, ry=4,
            fillColor=colors.HexColor("#FAFCFF"),
            strokeColor=BORDER,
            strokeWidth=0.75,
        )
    )

    # Helper to draw a table box with header and key columns.
    def draw_box(x_frac: float, y_mm: float, w_mm: float, title: str, fields: list[str]):
        x = x_frac * dw
        y = y_mm * mm
        w = w_mm * mm
        hdr_h = 4.2 * mm
        row_h = 2.85 * mm
        body_h = len(fields) * row_h + 1.4 * mm
        total_h = hdr_h + body_h

        # Box body.
        d.add(shapes.Rect(x, y, w, total_h, rx=2, ry=2, fillColor=WHITE, strokeColor=NAVY, strokeWidth=0.8))
        # Header band.
        d.add(shapes.Rect(x, y + body_h, w, hdr_h, rx=2, ry=2, fillColor=NAVY, strokeColor=NAVY, strokeWidth=0.5))
        # Square off bottom corners of header band.
        d.add(shapes.Rect(x, y + body_h, w, 1.6 * mm, fillColor=NAVY, strokeColor=NAVY, strokeWidth=0))
        d.add(shapes.String(x + 2.0 * mm, y + body_h + 1.0 * mm, title, fontName="Helvetica-Bold", fontSize=6.6, fillColor=WHITE))

        for i, field in enumerate(fields):
            fy = y + body_h - (i + 1) * row_h + 0.45 * mm
            fcolor = ACCENT if field.startswith("PK ") or field.startswith("PK/FK ") else (SLATE if field.startswith("FK ") else MUTED)
            fname = "Helvetica-Bold" if "PK" in field else "Helvetica"
            d.add(shapes.String(x + 2.0 * mm, fy, field, fontName=fname, fontSize=5.6, fillColor=fcolor))

        return {
            "left": x,
            "right": x + w,
            "cx": x + w / 2,
            "bottom": y,
            "top": y + total_h,
            "cy": y + total_h / 2,
        }

    def arrow_line(points: list[tuple[float, float]], label: str = "", label_pos: tuple[float, float] | None = None):
        flat = []
        for px, py in points:
            flat.extend([px, py])
        d.add(shapes.PolyLine(flat, strokeColor=ACCENT, strokeWidth=0.9))
        # Small dot at parent side, diamond/tick at child side.
        d.add(shapes.Circle(points[0][0], points[0][1], 1.6, fillColor=NAVY, strokeColor=NAVY))
        d.add(shapes.Circle(points[-1][0], points[-1][1], 1.8, fillColor=WHITE, strokeColor=ACCENT, strokeWidth=0.9))
        if label and label_pos:
            d.add(shapes.String(label_pos[0], label_pos[1], label, fontName="Helvetica-Bold", fontSize=5.8, fillColor=NAVY))

    # Row 1 (top): airports, aircraft, passengers
    b_airports = draw_box(0.03, 55, 47, "airports", ["PK airport_code", "city, name"])
    b_aircraft = draw_box(0.39, 55, 48, "aircraft", ["PK aircraft_id", "model, total_seats, status"])
    b_passengers = draw_box(0.76, 55, 52, "passengers", ["PK passenger_id", "full_name, dob", "email, phone"])

    # Row 2 (middle): employees, flights, bookings
    b_employees = draw_box(0.03, 27, 52, "employees", ["PK employee_id", "FK hub_airport -> airports", "full_name, role, status", "email, phone, hire_date"])
    b_flights = draw_box(0.37, 25, 56, "flights", ["PK flight_id", "FK origin_airport -> airports", "FK dest_airport -> airports", "FK aircraft_id -> aircraft", "flight_no, times, status"])
    b_bookings = draw_box(0.75, 25, 54, "bookings", ["PK booking_id", "FK passenger_id -> passengers", "FK flight_id -> flights", "seat_no, travel_class", "booking_status, special_request"])

    # Row 3 (bottom): pilots, crew_assignments
    b_pilots = draw_box(0.04, 3, 49, "pilots", ["PK/FK employee_id -> employees", "license_no, rank", "aircraft_rating, total_hours"])
    b_crew = draw_box(0.39, 3, 52, "crew_assignments", ["PK assignment_id", "FK flight_id -> flights", "FK employee_id -> employees", "duty_role"])

    # Relationships
    # airports -> employees (1:N)
    arrow_line([(b_airports["cx"], b_airports["bottom"]), (b_airports["cx"], b_employees["top"])], "1:N", (b_airports["cx"] + 1.5 * mm, 49.0 * mm))
    # airports -> flights (1:N for origin & dest)
    air_x = b_airports["right"]
    arrow_line(
        [(air_x, b_airports["cy"] - 0.8 * mm), (b_flights["left"] - 6 * mm, b_airports["cy"] - 0.8 * mm), (b_flights["left"] - 6 * mm, b_flights["top"] - 3.2 * mm), (b_flights["left"], b_flights["top"] - 3.2 * mm)],
        "1:N (origin/dest)",
        (b_airports["right"] + 6 * mm, b_airports["cy"] + 1.0 * mm),
    )
    # aircraft -> flights (1:N)
    arrow_line([(b_aircraft["cx"], b_aircraft["bottom"]), (b_aircraft["cx"], b_flights["top"])], "1:N", (b_aircraft["cx"] + 1.5 * mm, 49.5 * mm))
    # employees -> pilots (1:0..1)
    arrow_line([(b_employees["cx"], b_employees["bottom"]), (b_employees["cx"], b_pilots["top"])], "1:0..1", (b_employees["cx"] + 1.5 * mm, 21.0 * mm))
    # employees -> crew_assignments (1:N)
    arrow_line(
        [(b_employees["right"], b_employees["bottom"] + 3.5 * mm), (b_crew["left"] - 7 * mm, b_employees["bottom"] + 3.5 * mm), (b_crew["left"] - 7 * mm, b_crew["cy"]), (b_crew["left"], b_crew["cy"])],
        "1:N",
        (b_employees["right"] + 5 * mm, b_employees["bottom"] + 5.0 * mm),
    )
    # flights -> crew_assignments (1:N)
    arrow_line([(b_flights["cx"], b_flights["bottom"]), (b_flights["cx"], b_crew["top"])], "1:N", (b_flights["cx"] + 1.5 * mm, 21.8 * mm))
    # flights -> bookings (1:N)
    arrow_line([(b_flights["right"], b_flights["cy"]), (b_bookings["left"], b_flights["cy"])], "1:N", (b_flights["right"] + 2.8 * mm, b_flights["cy"] + 1.5 * mm))
    # passengers -> bookings (1:N)
    arrow_line([(b_passengers["cx"], b_passengers["bottom"]), (b_passengers["cx"], b_bookings["top"])], "1:N", (b_passengers["cx"] + 1.5 * mm, 49.5 * mm))

    return d


def fetch_table_schema(conn: sqlite3.Connection, table_name: str):
    """Return column metadata and foreign-key map for a table."""
    cols = conn.execute(f"PRAGMA table_info({table_name})").fetchall()
    fks = conn.execute(f"PRAGMA foreign_key_list({table_name})").fetchall()
    fk_map = {}
    for fk in fks:
        # fk tuple: (id, seq, table, from, to, on_update, on_delete, match)
        fk_map[fk[3]] = f"{fk[2]}({fk[4]})"
    return cols, fk_map


def make_cell_para(value, style: ParagraphStyle) -> Paragraph:
    """Escape XML entities and wrap a value as a ReportLab Paragraph."""
    if value is None:
        text = '<font color="#94A3B8"><i>NULL</i></font>'
    else:
        text = (
            str(value)
            .replace("&", "&amp;")
            .replace("<", "&lt;")
            .replace(">", "&gt;")
        )
    return Paragraph(text, style)


def build_pdf() -> None:
    if not DB_PATH.exists():
        print(f"Database not found at {DB_PATH}. Run create_db.py and seed_db.py first.", file=sys.stderr)
        sys.exit(1)

    OUTPUT_PDF.parent.mkdir(parents=True, exist_ok=True)

    page_size = landscape(A4)
    left_margin = 14 * mm
    right_margin = 14 * mm
    top_margin = 16 * mm
    bottom_margin = 15 * mm
    usable_width = page_size[0] - left_margin - right_margin

    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "DocTitle", parent=styles["Title"],
        fontName="Helvetica-Bold", fontSize=19, leading=22,
        textColor=NAVY, alignment=0, spaceAfter=5,
    )
    subtitle_style = ParagraphStyle(
        "DocSubtitle", parent=styles["Normal"],
        fontName="Helvetica", fontSize=9.2, leading=12,
        textColor=MUTED, spaceAfter=6,
    )
    section_style = ParagraphStyle(
        "SectionHeading", parent=styles["Heading1"],
        fontName="Helvetica-Bold", fontSize=12.5, leading=15,
        textColor=NAVY, spaceBefore=2, spaceAfter=2,
    )
    table_heading_style = ParagraphStyle(
        "TableHeading", parent=styles["Heading2"],
        fontName="Helvetica-Bold", fontSize=9.8, leading=12,
        textColor=NAVY, spaceBefore=4, spaceAfter=1.5,
    )
    desc_style = ParagraphStyle(
        "Desc", parent=styles["Normal"],
        fontName="Helvetica", fontSize=7.4, leading=9.2,
        textColor=MUTED, spaceAfter=2,
    )
    hdr_cell_style = ParagraphStyle(
        "HdrCell", parent=styles["Normal"],
        fontName="Helvetica-Bold", fontSize=6.8, leading=8.0,
        textColor=WHITE,
    )
    data_cell_style = ParagraphStyle(
        "DataCell", parent=styles["Normal"],
        fontName="Helvetica", fontSize=6.6, leading=7.8,
        textColor=SLATE,
    )
    schema_cell_style = ParagraphStyle(
        "SchemaCell", parent=styles["Normal"],
        fontName="Helvetica", fontSize=6.7, leading=8.0,
        textColor=SLATE,
    )
    code_style = ParagraphStyle(
        "CodeBlock", parent=styles["Code"],
        fontName="Courier", fontSize=5.35, leading=6.05,
        textColor=SLATE, backColor=CODE_BG,
        borderColor=BORDER, borderWidth=0.5, borderPadding=4,
        leftIndent=0, rightIndent=0,
    )
    kpi_label_style = ParagraphStyle(
        "KpiLabel", parent=styles["Normal"],
        fontName="Helvetica", fontSize=7.2, leading=9.0,
        textColor=MUTED, alignment=1,
    )
    kpi_val_style = ParagraphStyle(
        "KpiVal", parent=styles["Normal"],
        fontName="Helvetica-Bold", fontSize=14, leading=17,
        textColor=NAVY, alignment=1,
    )

    story = []

    with sqlite3.connect(DB_PATH) as conn:
        conn.execute("PRAGMA foreign_keys = ON;")

        # Gather summary stats.
        row_counts = {
            t: conn.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
            for t in TABLE_ORDER
        }
        total_rows = sum(row_counts.values())
        fk_violations = len(conn.execute("PRAGMA foreign_key_check").fetchall())
        gen_time = datetime.now().strftime("%Y-%m-%d %H:%M")

        # --- PAGE 1: Cover Summary + ER Diagram ---
        story.append(Paragraph("Airline RAG Prototype — Database Schema &amp; Data", title_style))
        story.append(
            Paragraph(
                f"Phase 2 SQLite Reference  •  <b>data/airline.db</b>  •  Foreign Keys: ON  •  Generated: {gen_time}",
                subtitle_style,
            )
        )

        # KPI cards row.
        kpis = [
            ("Tables", str(len(TABLE_ORDER))),
            ("Total Rows", str(total_rows)),
            ("Foreign Key Errors", str(fk_violations)),
            ("Airports / Aircraft", f"{row_counts['airports']} / {row_counts['aircraft']}"),
            ("Employees (Pilots)", f"{row_counts['employees']} ({row_counts['pilots']})"),
            ("Flights / Bookings", f"{row_counts['flights']} / {row_counts['bookings']}"),
        ]
        # Build single-row table with mini stacked cells.
        kpi_row = [[
            Paragraph(f"<b>{val}</b><br/><font size='6.8' color='#64748B'>{lbl}</font>",
                      ParagraphStyle("k", fontName="Helvetica", fontSize=12, leading=14, textColor=NAVY, alignment=1))
            for lbl, val in kpis
        ]]
        kpi_table = Table(kpi_row, colWidths=[usable_width / len(kpis)] * len(kpis))
        kpi_table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), LIGHT_BLUE),
            ("BOX", (0, 0), (-1, -1), 0.75, BORDER),
            ("INNERGRID", (0, 0), (-1, -1), 0.5, BORDER),
            ("TOPPADDING", (0, 0), (-1, -1), 5),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ]))
        story.append(kpi_table)
        story.append(Spacer(1, 3 * mm))

        # ER Diagram.
        story.append(Paragraph("Entity-Relationship Overview", section_style))
        story.append(Paragraph("All foreign keys are enforced via <font face='Courier'>PRAGMA foreign_keys = ON;</font>. Dates and times use ISO text format (e.g. <font face='Courier'>2026-12-24 09:30</font>).", desc_style))
        story.append(build_er_diagram(usable_width))
        story.append(Spacer(1, 3 * mm))

        # Compact table index.
        idx_headers = ["Table", "Rows", "Primary Key", "Foreign Keys", "Description"]
        idx_rows = [[Paragraph(h, hdr_cell_style) for h in idx_headers]]
        for t in TABLE_ORDER:
            cols, fk_map = fetch_table_schema(conn, t)
            pks = ", ".join(c[1] for c in cols if c[5] > 0)
            fks_str = ", ".join(f"{k} -> {v}" for k, v in fk_map.items()) if fk_map else "—"
            idx_rows.append([
                Paragraph(f"<b>{t}</b>", schema_cell_style),
                Paragraph(str(row_counts[t]), schema_cell_style),
                Paragraph(pks, schema_cell_style),
                Paragraph(fks_str, schema_cell_style),
                Paragraph(TABLE_DESCRIPTIONS[t], schema_cell_style),
            ])
        idx_col_widths = [usable_width * w for w in (0.14, 0.06, 0.13, 0.30, 0.37)]
        idx_table = Table(idx_rows, colWidths=idx_col_widths, repeatRows=1)
        idx_table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), NAVY),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [WHITE, STRIPE]),
            ("GRID", (0, 0), (-1, -1), 0.4, BORDER),
            ("TOPPADDING", (0, 0), (-1, -1), 2.3),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 2.3),
            ("LEFTPADDING", (0, 0), (-1, -1), 4),
            ("RIGHTPADDING", (0, 0), (-1, -1), 4),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ]))
        story.append(idx_table)

        # --- SECTION 2: Detailed Table Schemas ---
        story.append(PageBreak())
        story.append(Paragraph("1. Table Schemas &amp; Constraints", section_style))
        story.append(Paragraph("Column definitions extracted directly from <font face='Courier'>PRAGMA table_info()</font> and <font face='Courier'>PRAGMA foreign_key_list()</font>.", desc_style))

        schema_col_widths = [usable_width * w for w in (0.22, 0.13, 0.10, 0.10, 0.15, 0.30)]
        for s_idx, t in enumerate(TABLE_ORDER):
            if s_idx == 4:
                story.append(PageBreak())
                story.append(Paragraph("1. Table Schemas &amp; Constraints (continued)", section_style))
            cols, fk_map = fetch_table_schema(conn, t)
            s_rows = [[Paragraph(h, hdr_cell_style) for h in ["Column", "Type", "Not Null", "PK", "Default", "Foreign Key Reference"]]]
            for _, cname, ctype, notnull, dflt, pk in cols:
                s_rows.append([
                    Paragraph(f"<font face='Courier'><b>{cname}</b></font>", schema_cell_style),
                    Paragraph(ctype or "ANY", schema_cell_style),
                    Paragraph("YES" if notnull else "NO", schema_cell_style),
                    Paragraph("PK" if pk else "—", schema_cell_style),
                    Paragraph("NULL" if dflt is None else str(dflt), schema_cell_style),
                    Paragraph(fk_map.get(cname, "—"), schema_cell_style),
                ])
            st = Table(s_rows, colWidths=schema_col_widths, repeatRows=1)
            st.setStyle(TableStyle([
                ("BACKGROUND", (0, 0), (-1, 0), NAVY),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [WHITE, STRIPE]),
                ("GRID", (0, 0), (-1, -1), 0.35, BORDER),
                ("TOPPADDING", (0, 0), (-1, -1), 2.0),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 2.0),
                ("LEFTPADDING", (0, 0), (-1, -1), 4.5),
                ("RIGHTPADDING", (0, 0), (-1, -1), 4.5),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ]))
            block = [
                Paragraph(f"{t}  <font size='7.5' color='#64748B'>({row_counts[t]} rows) — {TABLE_DESCRIPTIONS[t]}</font>", table_heading_style),
                st,
                Spacer(1, 1.5 * mm),
            ]
            story.append(KeepTogether(block))

        # --- SECTION 2B: Exact SQL DDL (schema.sql) ---
        story.append(PageBreak())
        story.append(Paragraph("2. Full SQL Schema (src/db/schema.sql)", section_style))
        story.append(Paragraph("Verbatim DDL statements used to initialize <font face='Courier'>data/airline.db</font>, including <font face='Courier'>CHECK</font> and <font face='Courier'>UNIQUE</font> constraints.", desc_style))
        schema_sql = SCHEMA_PATH.read_text(encoding="utf-8").strip()
        story.append(Preformatted(schema_sql, code_style))

        # --- SECTION 3: Full Database Data ---
        # Deliberate page grouping so every page is balanced with zero orphan headers.
        page_breaks_before = {"pilots", "crew_assignments", "passengers", "bookings"}
        story.append(PageBreak())
        story.append(Paragraph("3. Complete Database Contents", section_style))
        story.append(Paragraph("Every row currently stored in <font face='Courier'>data/airline.db</font>. All names, emails, and phone numbers are fictional seed data.", desc_style))

        def make_data_table(headers: list[str], rows: list[tuple], widths: list[float], pad_v: float = 1.6) -> Table:
            t_rows = [[Paragraph(h, hdr_cell_style) for h in headers]]
            for r in rows:
                t_rows.append([make_cell_para(val, data_cell_style) for val in r])
            tbl = Table(t_rows, colWidths=widths, repeatRows=1)
            tbl.setStyle(TableStyle([
                ("BACKGROUND", (0, 0), (-1, 0), NAVY),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [WHITE, STRIPE]),
                ("GRID", (0, 0), (-1, -1), 0.3, BORDER),
                ("TOPPADDING", (0, 0), (-1, -1), pad_v),
                ("BOTTOMPADDING", (0, 0), (-1, -1), pad_v),
                ("LEFTPADDING", (0, 0), (-1, -1), 3.8),
                ("RIGHTPADDING", (0, 0), (-1, -1), 3.8),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ]))
            return tbl

        for idx, t in enumerate(TABLE_ORDER):
            if t in page_breaks_before:
                story.append(PageBreak())

            cursor = conn.execute(f"SELECT * FROM {t}")
            headers = [d[0] for d in cursor.description]
            rows = cursor.fetchall()

            heading = Paragraph(
                f"3.{idx + 1}  {t}  <font size='7.5' color='#64748B'>({len(rows)} rows)</font>",
                table_heading_style,
            )
            desc = Paragraph(TABLE_DESCRIPTIONS[t], desc_style)

            if t == "crew_assignments":
                # Display 48 narrow rows in two balanced side-by-side panels (24 each).
                mid = (len(rows) + 1) // 2
                gap = 6 * mm
                half_w = (usable_width - gap) / 2
                panel_widths = [half_w * w for w in DATA_COL_WEIGHTS[t]]
                left_tbl = make_data_table(headers, rows[:mid], panel_widths, pad_v=2.0)
                right_tbl = make_data_table(headers, rows[mid:], panel_widths, pad_v=2.0)
                wrapper = Table([[left_tbl, "", right_tbl]], colWidths=[half_w, gap, half_w])
                wrapper.setStyle(TableStyle([
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("LEFTPADDING", (0, 0), (-1, -1), 0),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 0),
                    ("TOPPADDING", (0, 0), (-1, -1), 0),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
                ]))
                story.append(KeepTogether([heading, desc, wrapper]))
            else:
                pad_v = 1.45 if t == "bookings" else (1.75 if t == "passengers" else 1.8)
                col_widths = [usable_width * w for w in DATA_COL_WEIGHTS[t]]
                dt = make_data_table(headers, rows, col_widths, pad_v=pad_v)
                story.append(KeepTogether([heading, desc, dt, Spacer(1, 2.5 * mm)]))

    doc = SimpleDocTemplate(
        str(OUTPUT_PDF),
        pagesize=page_size,
        leftMargin=left_margin,
        rightMargin=right_margin,
        topMargin=top_margin,
        bottomMargin=bottom_margin,
        title="Airline RAG Prototype - Database Schema and Data",
        author="Airline RAG Prototype",
    )
    doc.build(story, canvasmaker=NumberedCanvas)
    print(f"PDF exported to: {OUTPUT_PDF}")


if __name__ == "__main__":
    build_pdf()
