import os
import re
from datetime import datetime
from typing import List, Dict, Optional

try:
    import openpyxl
    from openpyxl.styles import PatternFill, Font, Alignment, Border, Side
    from openpyxl.utils import get_column_letter
    HAS_OPENPYXL = True
    C_HEADER_BG  = "1A2A4A"
    C_HEADER_FG  = "FFFFFF"
    C_PRESENT_BG = "D4EDDA"
    C_ABSENT_BG  = "F8D7DA"
    C_ALT_BG     = "F5F7FA"
    C_BORDER     = "BFC9D0"
    _thin   = Side(border_style="thin", color=C_BORDER)
    _border = Border(left=_thin, right=_thin, top=_thin, bottom=_thin)
except ImportError:
    HAS_OPENPYXL = False
    _thin   = None
    _border = None

def _safe_name(s):
    return re.sub(r'[\\/:*?"<>|]', "_", s).strip()

class ExcelWriter:
    def __init__(self, root_dir):
        self.root_dir = root_dir
        os.makedirs(root_dir, exist_ok=True)

    def _folder(self, teacher_name, subject_code):
        folder_name = _safe_name(f"{teacher_name}_{subject_code}")
        path = os.path.join(self.root_dir, folder_name)
        os.makedirs(path, exist_ok=True)
        return path

    def _filepath(self, teacher_name, subject_code, dt):
        folder = self._folder(teacher_name, subject_code)
        month_name = dt.strftime("%B_%Y")
        return os.path.join(folder, f"{month_name}.xlsx")

    def _sheet_name(self, dt):
        return dt.strftime("%B %Y")

    def save_session(self, teacher_name, subject_code, session_date, session_start, all_students, present_records):
        if not HAS_OPENPYXL:
            raise RuntimeError("openpyxl is not installed. Run: pip install openpyxl")
        dt = datetime.strptime(session_date, "%Y-%m-%d")
        filepath = self._filepath(teacher_name, subject_code, dt)
        sheet_name = self._sheet_name(dt)
        session_header = f"{dt.strftime('%d/%m')} {session_start[:5]}"
        if os.path.exists(filepath):
            wb = openpyxl.load_workbook(filepath)
        else:
            wb = openpyxl.Workbook()
            if "Sheet" in wb.sheetnames:
                del wb["Sheet"]
        if sheet_name in wb.sheetnames:
            ws = wb[sheet_name]
        else:
            ws = wb.create_sheet(title=sheet_name)
            self._init_sheet(ws, teacher_name, subject_code, sheet_name)
        present_rolls = {r["roll_no"]: r.get("timestamp", "") for r in present_records}
        self._ensure_student_rows(ws, all_students)
        col_idx = self._get_or_create_session_col(ws, session_header)
        for row_idx in range(4, ws.max_row + 1):
            roll_cell = ws.cell(row=row_idx, column=1)
            roll = roll_cell.value
            if not roll:
                continue
            cell = ws.cell(row=row_idx, column=col_idx)
            if str(roll) in present_rolls:
                ts = present_rolls[str(roll)]
                cell.value = f"P  {ts[11:19]}" if ts else "P"
                cell.fill = PatternFill("solid", fgColor=C_PRESENT_BG)
            else:
                cell.value = "A"
                cell.fill = PatternFill("solid", fgColor=C_ABSENT_BG)
            cell.alignment = Alignment(horizontal="center")
            cell.border = _border
        self._autofit(ws)
        wb.save(filepath)
        return filepath

    def _init_sheet(self, ws, teacher_name, subject_code, sheet_name):
        ws.merge_cells("A1:F1")
        title_cell = ws["A1"]
        title_cell.value = f"Attendance — {subject_code}  |  {teacher_name}  |  {sheet_name}"
        title_cell.font = Font(bold=True, size=12, color=C_HEADER_FG)
        title_cell.fill = PatternFill("solid", fgColor=C_HEADER_BG)
        title_cell.alignment = Alignment(horizontal="center", vertical="center")
        ws.row_dimensions[1].height = 22
        ws.row_dimensions[2].height = 6
        for col, label in enumerate(["Roll No", "Student Name"], start=1):
            c = ws.cell(row=3, column=col, value=label)
            c.font = Font(bold=True, color=C_HEADER_FG)
            c.fill = PatternFill("solid", fgColor=C_HEADER_BG)
            c.alignment = Alignment(horizontal="center")
            c.border = _border
        ws.column_dimensions["A"].width = 12
        ws.column_dimensions["B"].width = 24

    def _ensure_student_rows(self, ws, students):
        existing_rolls = set()
        for row in ws.iter_rows(min_row=4, max_col=2, values_only=True):
            if row[0]:
                existing_rolls.add(str(row[0]))
        students_sorted = sorted(students, key=lambda s: s["roll_no"])
        next_row = ws.max_row + 1 if ws.max_row >= 4 else 4
        for idx, stu in enumerate(students_sorted):
            if str(stu["roll_no"]) in existing_rolls:
                continue
            fill = PatternFill("solid", fgColor=C_ALT_BG) if idx % 2 else PatternFill()
            roll_cell = ws.cell(row=next_row, column=1, value=stu["roll_no"])
            name_cell = ws.cell(row=next_row, column=2, value=stu["name"])
            for cell in (roll_cell, name_cell):
                cell.fill = fill
                cell.alignment = Alignment(horizontal="left")
                cell.border = _border
            next_row += 1

    def _get_or_create_session_col(self, ws, header):
        for col in range(3, ws.max_column + 1):
            if ws.cell(row=3, column=col).value == header:
                return col
        col = ws.max_column + 1
        h = ws.cell(row=3, column=col, value=header)
        h.font = Font(bold=True, color=C_HEADER_FG)
        h.fill = PatternFill("solid", fgColor=C_HEADER_BG)
        h.alignment = Alignment(horizontal="center")
        h.border = _border
        ws.column_dimensions[get_column_letter(col)].width = 14
        return col

    def _autofit(self, ws):
        for col in ws.columns:
            max_len = 0
            col_letter = get_column_letter(col[0].column)
            for cell in col:
                try:
                    if cell.value:
                        max_len = max(max_len, len(str(cell.value)))
                except Exception:
                    pass
            if max_len > 0:
                ws.column_dimensions[col_letter].width = min(max_len + 4, 40)

    def open_folder(self, teacher_name, subject_code):
        import subprocess, os
        folder = self._folder(teacher_name, subject_code)
        os.makedirs(folder, exist_ok=True)
        env = dict(os.environ)
        env["DISPLAY"] = ":0"
        try:
            subprocess.Popen(["xdg-open", folder], env=env)
        except Exception as e:
            print("Open folder error:", e)
