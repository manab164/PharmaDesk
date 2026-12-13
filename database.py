"""SQLite database layer for PharmaDesk."""
import os
import sys
import sqlite3
from datetime import datetime


def resource_path(*parts):
    """Return a path to bundled read-only resources (templates/static)."""
    base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base, *parts)


def get_data_dir():
    """Use a per-user writable data directory, even when installed in Program Files."""
    if sys.platform == "win32":
        root = os.environ.get("LOCALAPPDATA") or os.path.expanduser("~")
        path = os.path.join(root, "PharmaDesk")
    else:
        path = os.path.join(os.path.expanduser("~"), ".pharmadesk")
    os.makedirs(path, exist_ok=True)
    return path


BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = get_data_dir()
DB_PATH = os.path.join(DATA_DIR, "pharmadesk.db")


def _convert_datetime(raw):
    value = raw.decode("utf-8")
    try:
        return datetime.fromisoformat(value)
    except ValueError:
        return value


sqlite3.register_converter("DATETIME", _convert_datetime)


def get_connection():
    conn = sqlite3.connect(DB_PATH, detect_types=sqlite3.PARSE_DECLTYPES)
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA journal_mode = WAL")
    return conn


def init_db():
    """Create a fresh database. Existing records are never imported from Access."""
    schemas = [
        """CREATE TABLE IF NOT EXISTS Products (
            ProductID INTEGER PRIMARY KEY AUTOINCREMENT,
            product_name TEXT NOT NULL, sku TEXT NOT NULL, batch_no TEXT,
            expiry_date DATETIME, purchase_price NUMERIC, selling_price NUMERIC,
            gst_rate REAL, stock_qty INTEGER, reorder_level INTEGER,
            hsn_sac TEXT, mrp NUMERIC, manufacturer TEXT)""",
        """CREATE TABLE IF NOT EXISTS ShopProfile (
            ProfileID INTEGER PRIMARY KEY AUTOINCREMENT, ShopName TEXT,
            ShopAddress TEXT, Email TEXT, DLNo TEXT, GSTIN TEXT, Phone TEXT,
            LogoPath TEXT)""",
        """CREATE TABLE IF NOT EXISTS Suppliers (
            SupplierID INTEGER PRIMARY KEY AUTOINCREMENT, SupplierName TEXT,
            Phone TEXT, Email TEXT, Address TEXT, GSTIN TEXT, StateName TEXT)""",
        """CREATE TABLE IF NOT EXISTS Purchases (
            PurchaseID INTEGER PRIMARY KEY AUTOINCREMENT, PurchaseNumber TEXT,
            SupplierID INTEGER, SupplierName TEXT, SupplierBillNumber TEXT,
            BillDate DATETIME, PaymentMode TEXT, PaymentTerms TEXT, DueDate DATETIME,
            StateOfSupply TEXT, Subtotal NUMERIC, DiscountAmount NUMERIC,
            TaxAmount NUMERIC, TotalAmount NUMERIC, CreatedAt DATETIME)""",
        """CREATE TABLE IF NOT EXISTS PurchaseItems (
            PurchaseItemID INTEGER PRIMARY KEY AUTOINCREMENT, PurchaseID INTEGER,
            ProductID INTEGER, ItemName TEXT, HSNCode TEXT, PackCount INTEGER,
            BatchNo TEXT, ExpiryDate DATETIME, MRP NUMERIC, Manufacturer TEXT,
            Quantity INTEGER, FreeQty INTEGER, UnitPrice NUMERIC,
            DiscountPercent REAL, DiscountAmount NUMERIC, TaxPercent REAL,
            TaxAmount NUMERIC, LineAmount NUMERIC)""",
        """CREATE TABLE IF NOT EXISTS Sales (
            SaleID INTEGER PRIMARY KEY AUTOINCREMENT, InvoiceNumber TEXT,
            SaleDate DATETIME, CustomerName TEXT, CustomerPhone TEXT,
            CustomerAddress TEXT, StateOfSupply TEXT, PaymentMode TEXT,
            PaymentTerms TEXT, DueDate DATETIME, Subtotal NUMERIC,
            DiscountAmount NUMERIC, TaxAmount NUMERIC, TotalAmount NUMERIC,
            CreatedAt DATETIME)""",
        """CREATE TABLE IF NOT EXISTS SaleItems (
            SaleItemID INTEGER PRIMARY KEY AUTOINCREMENT, SaleID INTEGER,
            ProductID INTEGER, ItemName TEXT, HSNCode TEXT, PackCount INTEGER,
            BatchNo TEXT, ExpiryDate DATETIME, MRP NUMERIC, Manufacturer TEXT,
            Quantity INTEGER, FreeQty INTEGER, UnitPrice NUMERIC,
            DiscountPercent REAL, DiscountAmount NUMERIC, TaxPercent REAL,
            TaxAmount NUMERIC, LineAmount NUMERIC)""",
        """CREATE TABLE IF NOT EXISTS StockMovements (
            MovementID INTEGER PRIMARY KEY AUTOINCREMENT, ProductID INTEGER,
            ChangeQty INTEGER, Reason TEXT, MovementDate DATETIME)""",
    ]
    with get_connection() as conn:
        for statement in schemas:
            conn.execute(statement)


def main():
    init_db()
    print(f"PharmaDesk SQLite database ready: {DB_PATH}")


if __name__ == "__main__":
    main()
