import subprocess
from datetime import datetime
from pathlib import Path

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side

ROOT = Path(__file__).resolve().parent
EXCEL_FILE = ROOT / "Мои изменения.xlsx"

STATUS_NAMES = {
    "M": "Изменён",
    "A": "Добавлен",
    "D": "Удалён",
    "R": "Переименован",
    "C": "Скопирован",
    "??": "Новый файл",
}

STATUS_COLORS = {
    "Изменён": "FFF4CC",
    "Добавлен": "D9EAD3",
    "Удалён": "F4CCCC",
    "Переименован": "D9D2E9",
    "Скопирован": "D9D2E9",
    "Новый файл": "CFE2F3",
}

THIN = Side(style="thin", color="B7B7B7")
BORDER = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)


def run_git(*arguments):
    try:
        result = subprocess.run(
            ["git", *arguments],
            cwd=str(ROOT),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        return result.stdout.strip()
    except Exception as error:
        return f"ОШИБКА GIT: {error}"


def read_changes():
    changes = []
    line_counts = {}

    output = run_git("diff", "--numstat", "HEAD")
    for line in output.splitlines():
        if not line.strip():
            continue

        parts = line.split("\t")
        if len(parts) < 3:
            continue

        added, deleted, file = parts[0], parts[1], parts[2]

        if added == "-":
            added = 0
        if deleted == "-":
            deleted = 0

        try:
            added = int(added)
            deleted = int(deleted)
        except ValueError:
            added = 0
            deleted = 0

        line_counts[file] = {
            "added": added,
            "deleted": deleted,
            "total": added + deleted,
        }

    output = run_git("diff", "--name-status", "HEAD")
    for line in output.splitlines():
        if not line.strip():
            continue

        parts = line.split("\t")
        status = parts[0]
        file = parts[-1]

        counts = line_counts.get(file, {"added": 0, "deleted": 0, "total": 0})
        changes.append({
            "status": STATUS_NAMES.get(status, status),
            "file": file,
            "added": counts["added"],
            "deleted": counts["deleted"],
            "total": counts["total"],
        })

    output = run_git("status", "--short")
    for line in output.splitlines():
        if not line.strip():
            continue

        status = line[:2].strip()
        file = line[3:].strip()

        if status != "??":
            continue

        changes.append({
            "status": STATUS_NAMES["??"],
            "file": file,
            "added": 0,
            "deleted": 0,
            "total": 0,
        })

    unique = []
    seen = set()

    for item in changes:
        key = item["file"]
        if key not in seen:
            unique.append(item)
            seen.add(key)

    return sorted(unique, key=lambda item: item["file"].lower())


def style_header(sheet, row, columns):
    for column, title in enumerate(columns, start=1):
        cell = sheet.cell(row=row, column=column, value=title)
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = PatternFill("solid", fgColor="2F5597")
        cell.alignment = Alignment(horizontal="center", vertical="center")
        cell.border = BORDER


def style_row(sheet, row, values, status=None):
    for column, value in enumerate(values, start=1):
        cell = sheet.cell(row=row, column=column, value=value)
        cell.border = BORDER
        cell.alignment = Alignment(vertical="center")

    if status and status in STATUS_COLORS:
        color = STATUS_COLORS[status]
        sheet.cell(row=row, column=2).fill = PatternFill("solid", fgColor=color)


def update_current_sheet(workbook, changes):
    if "Текущие изменения" in workbook.sheetnames:
        sheet = workbook["Текущие изменения"]
        sheet.delete_rows(2, sheet.max_row)
    else:
        sheet = workbook.create_sheet("Текущие изменения")

    sheet.sheet_view.showGridLines = False
    style_header(
        sheet,
        1,
        [
            "Время проверки",
            "Статус",
            "Файл",
            "Добавлено строк",
            "Удалено строк",
            "Всего изменено строк",
        ],
    )

    now = datetime.now().strftime("%d.%m.%Y %H:%M:%S")

    if not changes:
        style_row(
            sheet,
            2,
            [
                now,
                "Нет изменений",
                "Все файлы совпадают с последним коммитом",
                0,
                0,
                0,
            ],
        )
    else:
        for index, item in enumerate(changes, start=2):
            style_row(
                sheet,
                index,
                [
                    now,
                    item["status"],
                    item["file"],
                    item["added"],
                    item["deleted"],
                    item["total"],
                ],
                item["status"],
            )

    sheet.column_dimensions["A"].width = 22
    sheet.column_dimensions["B"].width = 18
    sheet.column_dimensions["C"].width = 80
    sheet.column_dimensions["D"].width = 18
    sheet.column_dimensions["E"].width = 18
    sheet.column_dimensions["F"].width = 22
    sheet.freeze_panes = "A2"

    return sheet


def append_history_sheet(workbook, changes):
    if "Журнал" in workbook.sheetnames:
        sheet = workbook["Журнал"]
    else:
        sheet = workbook.create_sheet("Журнал")
        sheet.sheet_view.showGridLines = False
        style_header(
            sheet,
            1,
            [
                "Дата и время",
                "Статус",
                "Файл",
                "Добавлено строк",
                "Удалено строк",
                "Всего изменено строк",
            ],
        )

    now = datetime.now().strftime("%d.%m.%Y %H:%M:%S")

    if not changes:
        row = sheet.max_row + 1
        style_row(
            sheet,
            row,
            [
                now,
                "Нет изменений",
                "Все файлы совпадают с последним коммитом",
                0,
                0,
                0,
            ],
        )
    else:
        for item in changes:
            row = sheet.max_row + 1
            style_row(
                sheet,
                row,
                [
                    now,
                    item["status"],
                    item["file"],
                    item["added"],
                    item["deleted"],
                    item["total"],
                ],
                item["status"],
            )

    sheet.column_dimensions["A"].width = 22
    sheet.column_dimensions["B"].width = 18
    sheet.column_dimensions["C"].width = 80
    sheet.column_dimensions["D"].width = 18
    sheet.column_dimensions["E"].width = 18
    sheet.column_dimensions["F"].width = 22
    sheet.freeze_panes = "A2"

    return sheet


def main():
    changes = read_changes()

    if EXCEL_FILE.exists():
        workbook = load_workbook(EXCEL_FILE)
    else:
        workbook = Workbook()
        workbook.remove(workbook.active)

    update_current_sheet(workbook, changes)
    append_history_sheet(workbook, changes)
    workbook.save(EXCEL_FILE)

    print("Отчёт обновлён:")
    print(EXCEL_FILE)


if __name__ == "__main__":
    main()
