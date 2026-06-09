"""Excel attendance report generation with openpyxl styling."""
import io
from datetime import date
from typing import Optional

import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils.dataframe import dataframe_to_rows
from sqlalchemy.orm import Session

from models.attendance import AttendanceLog
from models.user import Department, User


def generate_excel(
    db: Session,
    date_from: date,
    date_to: date,
    department_id: Optional[int] = None,
) -> io.BytesIO:
    q = (
        db.query(
            AttendanceLog,
            User.employee_id,
            User.first_name,
            User.last_name,
            Department.name.label("dept"),
        )
        .join(User, AttendanceLog.user_id == User.id)
        .outerjoin(Department, User.department_id == Department.id)
        .filter(AttendanceLog.date >= date_from, AttendanceLog.date <= date_to)
    )
    if department_id:
        q = q.filter(User.department_id == department_id)

    rows = q.order_by(AttendanceLog.date, User.last_name).all()

    data = []
    for log, emp_id, first, last, dept in rows:
        data.append({
            "Employee ID": emp_id,
            "First Name": first,
            "Last Name": last,
            "Department": dept or "-",
            "Date": log.date.strftime("%Y-%m-%d"),
            "Time In": log.time_in.strftime("%H:%M:%S") if log.time_in else "-",
            "Time Out": log.time_out.strftime("%H:%M:%S") if log.time_out else "-",
            "Status": log.status.title(),
            "Late (min)": log.late_minutes,
            "Confidence": f"{log.confidence_score:.1%}" if log.confidence_score else "-",
            "Manual": "Yes" if log.is_manual else "No",
            "Reason": log.manual_reason or "-",
        })

    df = pd.DataFrame(data) if data else pd.DataFrame(
        columns=["Employee ID", "First Name", "Last Name", "Department",
                 "Date", "Time In", "Time Out", "Status", "Late (min)",
                 "Confidence", "Manual", "Reason"]
    )

    wb = Workbook()
    ws = wb.active
    ws.title = "Attendance"

    # Title row
    ws.merge_cells("A1:L1")
    ws["A1"] = f"Attendance Report  |  {date_from}  to  {date_to}"
    ws["A1"].font = Font(bold=True, size=13)
    ws["A1"].alignment = Alignment(horizontal="center", vertical="center")
    ws.row_dimensions[1].height = 24
    ws.append([])  # blank spacer row

    header_fill = PatternFill("solid", fgColor="1E40AF")
    header_font = Font(color="FFFFFF", bold=True)

    for r_idx, row in enumerate(dataframe_to_rows(df, index=False, header=True), start=3):
        ws.append(row)
        if r_idx == 3:
            for cell in ws[r_idx]:
                cell.fill = header_fill
                cell.font = header_font
                cell.alignment = Alignment(horizontal="center")
        else:
            for cell in ws[r_idx]:
                cell.alignment = Alignment(horizontal="left")

    col_widths = [14, 14, 14, 18, 12, 10, 10, 10, 11, 11, 8, 30]
    for i, w in enumerate(col_widths, 1):
        ws.column_dimensions[ws.cell(row=1, column=i).column_letter].width = w

    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)
    return buf
