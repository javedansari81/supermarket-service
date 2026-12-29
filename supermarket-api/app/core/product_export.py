"""
Product export: the product list as an Excel (.xlsx) file
"""
import io
from typing import Iterable

from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill

from app.models.product import Product

TYPE_LABELS = {Product.TYPE_MANUFACTURER: "Manufacturer", Product.TYPE_OWN_PACKED: "Own packed",
               Product.TYPE_LOOSE: "Loose"}

# header, column width, value of a product
EXPORT_COLUMNS = [
    ("Product No", 12, lambda p: p.product_no),
    ("Product Name", 36, lambda p: p.product_name),
    ("Item Name", 24, lambda p: p.item_name),
    ("Product Type", 14, lambda p: TYPE_LABELS.get(p.product_type, p.product_type)),
    ("Brand", 16, lambda p: p.brand),
    ("Category", 18, lambda p: p.category.category_name if p.category else None),
    ("Barcode", 16, lambda p: p.barcode),
    ("PLU", 8, lambda p: p.plu_code),
    ("Pack Size", 10, lambda p: p.net_quantity),
    ("Pack Unit", 10, lambda p: p.net_unit),
    ("Unit", 8, lambda p: p.unit_type),
    ("HSN Code", 12, lambda p: p.hsn_code),
    ("GST %", 8, lambda p: p.tax_percent),
    ("Purchase Price", 14, lambda p: p.purchase_price),
    ("MRP", 10, lambda p: p.mrp),
    ("Selling Price", 13, lambda p: p.selling_price),
    ("Stock", 10, lambda p: p.stock_quantity),
    ("Reorder Level", 13, lambda p: p.reorder_level),
    ("Expiry Date", 12, lambda p: p.expiry_date),
    ("Locations", 24, lambda p: "; ".join(
        f"{link.location_code} ({link.role}{', primary' if link.is_primary else ''})"
        for link in p.locations) or None),
    ("Sell Online", 11, lambda p: "Yes" if p.sell_online else "No"),
    ("Status", 10, lambda p: (p.status or "").capitalize() or None),
]
TEXT_HEADERS = ("Product No", "Barcode", "HSN Code")


def build_product_export(products: Iterable[Product]) -> bytes:
    """Products sheet: a header row and one row per product"""
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "Products"
    bold, fill = Font(bold=True), PatternFill("solid", fgColor="DDEBF7")
    sheet.append([header for header, _width, _value in EXPORT_COLUMNS])
    for cell, (_header, width, _value) in zip(sheet[1], EXPORT_COLUMNS):
        cell.font, cell.fill = bold, fill
        sheet.column_dimensions[cell.column_letter].width = width

    text_cols = [i for i, (header, *_rest) in enumerate(EXPORT_COLUMNS) if header in TEXT_HEADERS]
    date_col = [header for header, *_rest in EXPORT_COLUMNS].index("Expiry Date")
    for product in products:
        sheet.append([value(product) for _header, _width, value in EXPORT_COLUMNS])
        row = sheet[sheet.max_row]
        for i in text_cols:
            row[i].number_format = "@"
        row[date_col].number_format = "DD/MM/YYYY"
    sheet.freeze_panes = "A2"
    sheet.auto_filter.ref = sheet.dimensions

    buffer = io.BytesIO()
    workbook.save(buffer)
    return buffer.getvalue()
