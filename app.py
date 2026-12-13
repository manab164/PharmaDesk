import os
import json
from datetime import date, datetime, timedelta
from werkzeug.utils import secure_filename
from flask import Flask, render_template, request, redirect, url_for, flash, abort, send_from_directory
from database import get_connection, init_db, BASE_DIR, DATA_DIR, resource_path

# In the one-folder EXE build, templates and static will be placed beside the EXE.
# BASE_DIR comes from database.py and points beside the EXE when frozen.
TEMPLATE_FOLDER = resource_path("templates")
STATIC_FOLDER = resource_path("static")

app = Flask(
    __name__,
    template_folder=TEMPLATE_FOLDER,
    static_folder=STATIC_FOLDER
)
app.secret_key = os.environ.get("PHARMACY_SECRET_KEY", "replace-this-secret")
app.config["MAX_CONTENT_LENGTH"] = 3 * 1024 * 1024

# User-uploaded files are stored in the per-user writable application data folder.
UPLOAD_FOLDER = os.path.join(DATA_DIR, "uploads")
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

@app.route("/user-uploads/<path:filename>")
def user_upload(filename):
    return send_from_directory(UPLOAD_FOLDER, filename)
ALLOWED_LOGO_EXTENSIONS = {"png", "jpg", "jpeg", "webp"}

@app.template_filter("money")
def money(value):
    return f"₹{float(value or 0):,.2f}"

def get_shop():
    c = get_connection(); q = c.cursor()
    q.execute("""SELECT ProfileID, ShopName, ShopAddress, Email,
                 DLNo, GSTIN, Phone, LogoPath FROM ShopProfile ORDER BY ProfileID LIMIT 1""")
    row = q.fetchone(); c.close()
    return row

def parse_date(value, default=None):
    if not value:
        return default
    return datetime.strptime(value, "%Y-%m-%d")

def next_month_number(cur, table, number_field, prefix=""):
    # YYYYMM001; count records already created in the current month.
    now = datetime.now()
    start = datetime(now.year, now.month, 1)
    end = datetime(now.year + 1, 1, 1) if now.month == 12 else datetime(now.year, now.month + 1, 1)
    cur.execute(
        f"SELECT COUNT(*) FROM [{table}] WHERE CreatedAt >= ? AND CreatedAt < ?",
        (start, end)
    )
    serial = (cur.fetchone()[0] or 0) + 1
    return f"{prefix}{now.year}{now.month:02d}{serial:03d}"

def get_products(cur):
    cur.execute("""SELECT ProductID, product_name, sku, hsn_sac, batch_no,
                   expiry_date, mrp, manufacturer, stock_qty,
                   purchase_price, selling_price, gst_rate
                   FROM Products ORDER BY product_name""")
    return cur.fetchall()

def product_lookup(cur, product_id):
    cur.execute("""SELECT ProductID, product_name, sku, hsn_sac, batch_no,
                   expiry_date, mrp, manufacturer, stock_qty,
                   purchase_price, selling_price, gst_rate
                   FROM Products WHERE ProductID=?""", (product_id,))
    return cur.fetchone()

def save_stock_movement(cur, product_id, qty, reason):
    cur.execute("""INSERT INTO StockMovements
                   (ProductID, ChangeQty, Reason, MovementDate)
                   VALUES (?, ?, ?, ?)""",
                (product_id, qty, reason, datetime.now()))

@app.route("/")
def dashboard():
    c=get_connection(); q=c.cursor()
    q.execute("SELECT COUNT(*) FROM Products"); product_count=q.fetchone()[0]
    q.execute("SELECT COUNT(*) FROM Products WHERE stock_qty <= reorder_level")
    low_stock=q.fetchone()[0]
    now=datetime.now(); start=datetime(now.year,now.month,1)
    end=datetime(now.year+1,1,1) if now.month==12 else datetime(now.year,now.month+1,1)
    q.execute("SELECT COUNT(*), SUM(TotalAmount) FROM Sales WHERE SaleDate>=? AND SaleDate<?",(start,end))
    sales_count,sales_total=q.fetchone()
    q.execute("SELECT COUNT(*), SUM(TotalAmount) FROM Purchases WHERE BillDate>=? AND BillDate<?",(start,end))
    purchase_count,purchase_total=q.fetchone()
    q.execute("""SELECT product_name, sku, hsn_sac, batch_no, expiry_date, mrp,
                 manufacturer, stock_qty, reorder_level FROM Products ORDER BY product_name""")
    all_products=q.fetchall()
    # Last six calendar months, including the current month.
    sales_chart=[]
    for offset in range(5,-1,-1):
        month_index=now.year*12+(now.month-1)-offset
        year,month=divmod(month_index,12); month+=1
        month_start=datetime(year,month,1)
        month_end=datetime(year+1,1,1) if month==12 else datetime(year,month+1,1)
        q.execute("SELECT SUM(TotalAmount) FROM Sales WHERE SaleDate>=? AND SaleDate<?",(month_start,month_end))
        sales_chart.append({"label":month_start.strftime("%b %Y"),"total":float(q.fetchone()[0] or 0)})
    c.close()
    return render_template("dashboard.html",product_count=product_count,low_stock=low_stock,
        sales_count=sales_count or 0,sales_total=sales_total or 0,
        purchase_count=purchase_count or 0,purchase_total=purchase_total or 0,
        all_products=all_products,sales_chart=sales_chart)

@app.route("/shop-profile",methods=["GET","POST"])
def shop_profile():
    if request.method=="POST":
        name=request.form.get("shop_name","").strip()
        address=request.form.get("shop_address","").strip()
        phone=request.form.get("phone","").strip()
        email=request.form.get("email","").strip()
        dl=request.form.get("dl_no","").strip()
        gstin=request.form.get("gstin","").strip().upper()
        if not name or not address or not phone:
            flash("Shop name, address and phone are required.","error")
            return redirect(url_for("shop_profile"))
        old=get_shop(); logo=old[7] if old else None
        upload=request.files.get("logo")
        if upload and upload.filename:
            safe=secure_filename(upload.filename)
            ext=safe.rsplit(".",1)[-1].lower() if "." in safe else ""
            if ext not in ALLOWED_LOGO_EXTENSIONS:
                flash("Logo must be PNG, JPG, JPEG or WEBP.","error")
                return redirect(url_for("shop_profile"))
            filename="shop_logo."+ext
            upload.save(os.path.join(UPLOAD_FOLDER,filename))
            logo="uploads/"+filename
        c=get_connection(); q=c.cursor()
        if old:
            q.execute("""UPDATE ShopProfile SET ShopName=?,ShopAddress=?,Email=?,
                DLNo=?,GSTIN=?,Phone=?,LogoPath=? WHERE ProfileID=?""",
                (name,address,email,dl,gstin,phone,logo,old[0]))
        else:
            q.execute("""INSERT INTO ShopProfile
                (ShopName,ShopAddress,Email,DLNo,GSTIN,Phone,LogoPath)
                VALUES (?,?,?,?,?,?,?)""",(name,address,email,dl,gstin,phone,logo))
        c.commit(); c.close()
        flash("Shop profile saved.","success")
        return redirect(url_for("shop_profile"))
    return render_template("shop_profile.html",profile=get_shop())

@app.route("/suppliers",methods=["GET","POST"])
def suppliers():
    c=get_connection(); q=c.cursor()
    if request.method=="POST":
        name=request.form.get("supplier_name","").strip()
        if not name:
            flash("Supplier name is required.","error")
        else:
            q.execute("""INSERT INTO Suppliers
                (SupplierName,Phone,Email,Address,GSTIN,StateName)
                VALUES (?,?,?,?,?,?)""",
                (name,request.form.get("phone",""),request.form.get("email",""),
                 request.form.get("address",""),request.form.get("gstin",""),
                 request.form.get("state","")))
            c.commit(); flash("Supplier added.","success")
        c.close(); return redirect(url_for("suppliers"))
    q.execute("""SELECT SupplierID,SupplierName,Phone,Email,Address,GSTIN,StateName
                 FROM Suppliers ORDER BY SupplierName""")
    rows=q.fetchall(); c.close()
    return render_template("suppliers.html",suppliers=rows)

@app.route("/products",methods=["GET","POST"])
def products():
    c=get_connection(); q=c.cursor()
    if request.method=="POST":
        try:
            name=request.form["product_name"].strip()
            sku=request.form["sku"].strip()
            qty=int(request.form.get("stock_qty") or 0)
            if not name or not sku: raise ValueError("Name and SKU are required.")
            q.execute("""INSERT INTO Products
                (product_name,sku,batch_no,expiry_date,purchase_price,selling_price,
                 gst_rate,stock_qty,reorder_level,hsn_sac,mrp,manufacturer)
                VALUES (?,?,?,?,?,?,?,?,?,?,?,?)""",
                (name,sku,request.form.get("batch_no",""),
                 parse_date(request.form.get("expiry_date")),
                 float(request.form.get("purchase_price") or 0),
                 float(request.form.get("selling_price") or 0),
                 float(request.form.get("gst_rate") or 0),qty,
                 int(request.form.get("reorder_level") or 5),
                 request.form.get("hsn_sac",""),
                 float(request.form.get("mrp") or request.form.get("selling_price") or 0),
                 request.form.get("manufacturer","")))
            c.commit(); flash("Product added.","success")
        except Exception as e:
            c.rollback(); flash(f"Could not add product: {e}","error")
        c.close(); return redirect(url_for("products"))
    rows=get_products(q); c.close()
    return render_template("products.html",products=rows)

@app.route("/stock",methods=["GET","POST"])
def stock():
    c=get_connection(); q=c.cursor()
    if request.method=="POST":
        try:
            pid=int(request.form["product_id"]); change=int(request.form["change_qty"])
            p=product_lookup(q,pid)
            if not p: raise ValueError("Product not found.")
            if p[8]+change<0: raise ValueError("Stock cannot become negative.")
            q.execute("UPDATE Products SET stock_qty=? WHERE ProductID=?",(p[8]+change,pid))
            save_stock_movement(q,pid,change,request.form.get("reason","Manual adjustment"))
            c.commit(); flash("Stock quantity updated.","success")
        except Exception as e:
            c.rollback(); flash(str(e),"error")
        c.close(); return redirect(url_for("stock"))
    rows=get_products(q); c.close()
    return render_template("stock.html",products=rows)

@app.route("/stock/update-price/<int:product_id>",methods=["POST"])
def update_stock_price(product_id):
    c=get_connection(); q=c.cursor()
    try:
        price=float(request.form.get("selling_price") or 0)
        if price < 0: raise ValueError("Sale price cannot be negative.")
        q.execute("UPDATE Products SET selling_price=? WHERE ProductID=?",(price,product_id))
        if q.rowcount == 0: raise ValueError("Product not found.")
        c.commit(); flash("Sale price updated.","success")
    except Exception as e:
        c.rollback(); flash(str(e),"error")
    c.close()
    return redirect(url_for("stock"))

@app.route("/stock/delete/<int:product_id>",methods=["POST"])
def delete_stock_product(product_id):
    c=get_connection(); q=c.cursor()
    try:
        q.execute("SELECT product_name FROM Products WHERE ProductID=?",(product_id,))
        product=q.fetchone()
        if not product: raise ValueError("Product not found.")
        q.execute("SELECT COUNT(*) FROM SaleItems WHERE ProductID=?",(product_id,))
        sales_count=q.fetchone()[0]
        q.execute("SELECT COUNT(*) FROM PurchaseItems WHERE ProductID=?",(product_id,))
        purchases_count=q.fetchone()[0]
        if sales_count or purchases_count:
            raise ValueError("This medicine has purchase or sales history and cannot be deleted, to protect invoice records.")
        q.execute("DELETE FROM StockMovements WHERE ProductID=?",(product_id,))
        q.execute("DELETE FROM Products WHERE ProductID=?",(product_id,))
        c.commit(); flash(f"{product[0]} deleted from stock.","success")
    except Exception as e:
        c.rollback(); flash(str(e),"error")
    c.close()
    return redirect(url_for("stock"))

@app.route("/purchase",methods=["GET","POST"])
def purchase():
    c=get_connection(); q=c.cursor()
    if request.method=="POST":
        try:
            supplier_id=int(request.form["supplier_id"])
            q.execute("SELECT SupplierName FROM Suppliers WHERE SupplierID=?",(supplier_id,))
            supplier=q.fetchone()
            if not supplier: raise ValueError("Select a valid supplier.")
            bill_date=parse_date(request.form.get("bill_date"),datetime.now())
            due_date=parse_date(request.form.get("due_date"))
            payment_mode=request.form.get("payment_mode","Cash")
            terms=request.form.get("payment_terms","Due on Receipt")
            state=request.form.get("state_of_supply","")
            item_names=request.form.getlist("item_name[]")
            qtys=request.form.getlist("quantity[]")
            free_qtys=request.form.getlist("free_qty[]")
            prices=request.form.getlist("unit_price[]")
            discounts=request.form.getlist("discount_percent[]")
            taxes=request.form.getlist("tax_percent[]")
            batches=request.form.getlist("batch_no[]")
            expiries=request.form.getlist("expiry_date[]")
            mrps=request.form.getlist("mrp[]")
            manufacturers=request.form.getlist("manufacturer[]")
            counts=request.form.getlist("pack_count[]")
            hsn_codes=request.form.getlist("hsn_code[]")
            items=[]; subtotal=discount_total=tax_total=0.0
            for i,item_name in enumerate(item_names):
                item_name=(item_name or "").strip()
                if not item_name: continue
                qty=int(qtys[i] or 0); free=int(free_qtys[i] or 0)
                if qty<1: continue
                # Match typed item to inventory by name; create a product master
                # automatically when this is the first purchase of the item.
                q.execute("SELECT ProductID FROM Products WHERE product_name=?",(item_name,))
                existing=q.fetchone()
                if existing:
                    p=product_lookup(q,int(existing[0]))
                else:
                    sku="PUR"+datetime.now().strftime("%y%m%d%H%M%S%f")[-14:]+str(i)
                    q.execute("""INSERT INTO Products
                        (product_name,sku,batch_no,expiry_date,purchase_price,selling_price,
                         gst_rate,stock_qty,reorder_level,hsn_sac,mrp,manufacturer)
                        VALUES (?,?,?,?,?,?,?,?,?,?,?,?)""",
                        (item_name,sku,batches[i] or "",
                         parse_date(expiries[i]) if expiries[i] else None,
                         float(prices[i] or 0),float(prices[i] or 0),
                         float(taxes[i] or 0),0,5,hsn_codes[i] or "",
                         float(mrps[i] or 0),manufacturers[i] or ""))
                    new_product_id = q.lastrowid
                    p=product_lookup(q,int(new_product_id))
                price=float(prices[i] or 0); disc_pct=float(discounts[i] or 0); tax_pct=float(taxes[i] or 0)
                gross=price*qty
                disc=round(gross*disc_pct/100,2)
                taxable=round(gross-disc,2)
                tax=round(taxable*tax_pct/100,2)
                line=round(taxable+tax,2)
                subtotal+=gross; discount_total+=disc; tax_total+=tax
                items.append((p,qty,free,price,disc_pct,disc,tax_pct,tax,line,
                    batches[i] or p[4],parse_date(expiries[i]) if expiries[i] else p[5],
                    float(mrps[i] or p[6] or 0),manufacturers[i] or p[7],
                    int(counts[i] or 0),hsn_codes[i] or p[3]))
            if not items: raise ValueError("Add at least one purchase item.")
            total=round(subtotal-discount_total+tax_total,2)
            purchase_no=next_month_number(q,"Purchases","PurchaseNumber","P")
            q.execute("""INSERT INTO Purchases
                (PurchaseNumber,SupplierID,SupplierName,SupplierBillNumber,BillDate,
                 PaymentMode,PaymentTerms,DueDate,StateOfSupply,Subtotal,
                 DiscountAmount,TaxAmount,TotalAmount,CreatedAt)
                VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                (purchase_no,supplier_id,supplier[0],request.form.get("supplier_bill_number",""),
                 bill_date,payment_mode,terms,due_date,state,subtotal,discount_total,
                 tax_total,total,datetime.now()))
            purchase_id = int(q.lastrowid)
            for item in items:
                p,qty,free,price,disc_pct,disc,tax_pct,tax,line,batch,expiry,mrp,mfr,count,hsn=item
                q.execute("""INSERT INTO PurchaseItems
                    (PurchaseID,ProductID,ItemName,HSNCode,PackCount,BatchNo,ExpiryDate,
                     MRP,Manufacturer,Quantity,FreeQty,UnitPrice,DiscountPercent,
                     DiscountAmount,TaxPercent,TaxAmount,LineAmount)
                    VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                    (purchase_id,p[0],p[1],hsn,count,batch,expiry,mrp,mfr,qty,free,
                     price,disc_pct,disc,tax_pct,tax,line))
                q.execute("""UPDATE Products SET stock_qty=stock_qty+?,
                    batch_no=?,expiry_date=?,purchase_price=?,mrp=?,manufacturer=?,
                    hsn_sac=?,gst_rate=? WHERE ProductID=?""",
                    (qty+free,batch,expiry,price,mrp,mfr,hsn,tax_pct,p[0]))
                save_stock_movement(q,p[0],qty+free,f"Purchase {purchase_no}")
            c.commit(); c.close()
            flash(f"Purchase saved. Purchase number: {purchase_no}","success")
            return redirect(url_for("purchase"))
        except Exception as e:
            c.rollback(); c.close(); flash(f"Purchase failed: {e}","error")
            return redirect(url_for("purchase"))
    q.execute("SELECT SupplierID,SupplierName FROM Suppliers ORDER BY SupplierName")
    suppliers_rows=q.fetchall(); c.close()
    return render_template("purchase.html",suppliers=suppliers_rows,
                           today=date.today().isoformat())

@app.route("/sale",methods=["GET","POST"])
def sale():
    c=get_connection(); q=c.cursor()
    if request.method=="POST":
        try:
            customer=request.form.get("customer_name","").strip() or "Walk-in Customer"
            phone=request.form.get("customer_phone","")
            address=request.form.get("customer_address","")
            state=request.form.get("state_of_supply","")
            mode=request.form.get("payment_mode","Cash")
            terms=request.form.get("payment_terms","Due on Receipt")
            sale_date=parse_date(request.form.get("sale_date"),datetime.now())
            due_date=parse_date(request.form.get("due_date"))
            pids=request.form.getlist("product_id[]")
            qtys=request.form.getlist("quantity[]")
            free_qtys=request.form.getlist("free_qty[]")
            prices=request.form.getlist("unit_price[]")
            discounts=request.form.getlist("discount_percent[]")
            taxes=request.form.getlist("tax_percent[]")
            batches=request.form.getlist("batch_no[]")
            expiries=request.form.getlist("expiry_date[]")
            mrps=request.form.getlist("mrp[]")
            manufacturers=request.form.getlist("manufacturer[]")
            counts=request.form.getlist("pack_count[]")
            hsn_codes=request.form.getlist("hsn_code[]")
            items=[]; subtotal=discount_total=tax_total=0.0
            for i,pid in enumerate(pids):
                if not pid: continue
                qty=int(qtys[i] or 0); free=int(free_qtys[i] or 0)
                if qty<1: continue
                p=product_lookup(q,int(pid))
                if not p: raise ValueError("Invalid product selected.")
                if p[8] < qty+free:
                    raise ValueError(f"Insufficient stock for {p[1]}. Available: {p[8]}")
                price=float(p[10] or 0)
                disc_pct=float(discounts[i] or 0); tax_pct=float(taxes[i] or p[11] or 0)
                gross=price*qty
                disc=round(gross*disc_pct/100,2)
                taxable=round(gross-disc,2)
                tax=round(taxable*tax_pct/100,2)
                line=round(taxable+tax,2)
                subtotal+=gross; discount_total+=disc; tax_total+=tax
                items.append((p,qty,free,price,disc_pct,disc,tax_pct,tax,line,
                    batches[i] or p[4],parse_date(expiries[i]) if expiries[i] else p[5],
                    float(mrps[i] or p[6] or 0),manufacturers[i] or p[7],
                    int(counts[i] or 0),hsn_codes[i] or p[3]))
            if not items: raise ValueError("Add at least one sale item.")
            total=round(subtotal-discount_total+tax_total,2)
            invoice_no=next_month_number(q,"Sales","InvoiceNumber","")
            q.execute("""INSERT INTO Sales
                (InvoiceNumber,SaleDate,CustomerName,CustomerPhone,CustomerAddress,
                 StateOfSupply,PaymentMode,PaymentTerms,DueDate,Subtotal,
                 DiscountAmount,TaxAmount,TotalAmount,CreatedAt)
                VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                (invoice_no,sale_date,customer,phone,address,state,mode,terms,
                 due_date,subtotal,discount_total,tax_total,total,datetime.now()))
            sale_id = int(q.lastrowid)
            for item in items:
                p,qty,free,price,disc_pct,disc,tax_pct,tax,line,batch,expiry,mrp,mfr,count,hsn=item
                q.execute("""INSERT INTO SaleItems
                    (SaleID,ProductID,ItemName,HSNCode,PackCount,BatchNo,ExpiryDate,
                     MRP,Manufacturer,Quantity,FreeQty,UnitPrice,DiscountPercent,
                     DiscountAmount,TaxPercent,TaxAmount,LineAmount)
                    VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                    (sale_id,p[0],p[1],hsn,count,batch,expiry,mrp,mfr,qty,free,
                     price,disc_pct,disc,tax_pct,tax,line))
                q.execute("UPDATE Products SET stock_qty=stock_qty-? WHERE ProductID=?",
                          (qty+free,p[0]))
                save_stock_movement(q,p[0],-(qty+free),f"Sale {invoice_no}")
            c.commit(); c.close()
            return redirect(url_for("sale_invoice",sale_id=sale_id))
        except Exception as e:
            c.rollback(); c.close(); flash(f"Sale failed: {e}","error")
            return redirect(url_for("sale"))
    products_rows=get_products(q); c.close()
    product_json = json.dumps([{"id":p[0],"name":p[1],"hsn":p[3] or "",
        "batch":p[4] or "", "expiry":p[5].strftime("%Y-%m-%d") if p[5] else "",
        "mrp":float(p[6] or 0),"mfr":p[7] or "", "price":float(p[10] or 0),
        "tax":float(p[11] or 0)} for p in products_rows])
    return render_template("sale.html",products=products_rows,
                           product_json=product_json,today=date.today().isoformat())

def load_invoice(kind, record_id):
    c=get_connection(); q=c.cursor()
    if kind=="sale":
        q.execute("""SELECT SaleID,InvoiceNumber,SaleDate,CustomerName,CustomerPhone,
            CustomerAddress,StateOfSupply,PaymentMode,PaymentTerms,DueDate,
            Subtotal,DiscountAmount,TaxAmount,TotalAmount FROM Sales WHERE SaleID=?""",(record_id,))
        header=q.fetchone()
        q.execute("""SELECT ItemName,HSNCode,PackCount,BatchNo,ExpiryDate,MRP,Manufacturer,
            Quantity,FreeQty,UnitPrice,DiscountPercent,DiscountAmount,TaxPercent,TaxAmount,LineAmount
            FROM SaleItems WHERE SaleID=? ORDER BY SaleItemID""",(record_id,))
    else:
        q.execute("""SELECT PurchaseID,PurchaseNumber,BillDate,SupplierName,SupplierBillNumber,
            PaymentMode,PaymentTerms,DueDate,StateOfSupply,Subtotal,DiscountAmount,
            TaxAmount,TotalAmount FROM Purchases WHERE PurchaseID=?""",(record_id,))
        header=q.fetchone()
        q.execute("""SELECT ItemName,HSNCode,PackCount,BatchNo,ExpiryDate,MRP,Manufacturer,
            Quantity,FreeQty,UnitPrice,DiscountPercent,DiscountAmount,TaxPercent,TaxAmount,LineAmount
            FROM PurchaseItems WHERE PurchaseID=? ORDER BY PurchaseItemID""",(record_id,))
    items=q.fetchall(); c.close()
    if not header: abort(404)
    return header,items

def amount_in_words_indian(amount):
    ones=["Zero","One","Two","Three","Four","Five","Six","Seven","Eight","Nine",
          "Ten","Eleven","Twelve","Thirteen","Fourteen","Fifteen","Sixteen","Seventeen","Eighteen","Nineteen"]
    tens=["","","Twenty","Thirty","Forty","Fifty","Sixty","Seventy","Eighty","Ninety"]
    def under_thousand(n):
        parts=[]
        if n>=100:
            parts.extend([ones[n//100],"Hundred"]); n%=100
        if n>=20:
            parts.append(tens[n//10]); n%=10
        if n: parts.append(ones[n])
        return " ".join(parts)
    n=int(round(float(amount or 0)))
    if n==0: return "Zero Rupees only"
    parts=[]
    for value,label in [(10000000,"Crore"),(100000,"Lakh"),(1000,"Thousand"),(1,"")]:
        chunk=n//value
        if chunk:
            parts.append(under_thousand(chunk)+(" "+label if label else "")); n%=value
    return " ".join(parts)+" Rupees only"


def sale_tax_summary(items):
    grouped={}
    for item in items:
        hsn=item[1] or "-"
        taxable=round(float(item[9] or 0)*int(item[7] or 0)-float(item[11] or 0),2)
        rate=float(item[12] or 0)
        row=grouped.setdefault(hsn,{"hsn":hsn,"taxable":0.0,"rate":rate,"cgst":0.0,"sgst":0.0})
        row["taxable"]+=taxable
        tax=round(taxable*rate/100,2)
        row["cgst"]+=round(tax/2,2); row["sgst"]+=round(tax-tax/2,2)
    return list(grouped.values())

@app.route("/sale-invoice/<int:sale_id>")
def sale_invoice(sale_id):
    header,items=load_invoice("sale",sale_id)
    round_off=round(round(float(header[13] or 0))-float(header[13] or 0),2)
    payable=round(float(header[13] or 0)+round_off,2)
    return render_template("transaction_invoice.html",kind="SALE",header=header,
        items=items,shop=get_shop(),tax_summary=sale_tax_summary(items),
        amount_words=amount_in_words_indian(payable),round_off=round_off,payable=payable)

@app.route("/purchase-invoice/<int:purchase_id>")
def purchase_invoice(purchase_id):
    header,items=load_invoice("purchase",purchase_id)
    return render_template("transaction_invoice.html",kind="PURCHASE",header=header,
                           items=items,shop=get_shop())

@app.route("/reports")
def reports():
    month=request.args.get("month") or date.today().strftime("%Y-%m")
    try:
        start=datetime.strptime(month+"-01","%Y-%m-%d")
    except ValueError:
        flash("Invalid month.","error"); return redirect(url_for("reports"))
    end=datetime(start.year+1,1,1) if start.month==12 else datetime(start.year,start.month+1,1)
    c=get_connection(); q=c.cursor()
    q.execute("""SELECT COUNT(*),SUM(TotalAmount),SUM(DiscountAmount),SUM(TaxAmount)
                 FROM Sales WHERE SaleDate>=? AND SaleDate<?""",(start,end))
    sales_summary=q.fetchone()
    q.execute("""SELECT COUNT(*),SUM(TotalAmount) FROM Purchases
                 WHERE BillDate>=? AND BillDate<?""",(start,end))
    purchase_summary=q.fetchone()
    q.execute("""SELECT SaleID,InvoiceNumber,SaleDate,CustomerName,PaymentMode,TotalAmount
                 FROM Sales WHERE SaleDate>=? AND SaleDate<? ORDER BY SaleDate DESC""",(start,end))
    sales_rows=q.fetchall()
    q.execute("""SELECT PurchaseID,PurchaseNumber,BillDate,SupplierName,PaymentMode,TotalAmount
                 FROM Purchases WHERE BillDate>=? AND BillDate<? ORDER BY BillDate DESC""",(start,end))
    purchase_rows=q.fetchall()
    c.close()
    return render_template("reports.html",month=month,sales_summary=sales_summary,
        purchase_summary=purchase_summary,sales=sales_rows,purchases=purchase_rows)

@app.route("/purchase-history")
def purchase_history():
    c=get_connection(); q=c.cursor()
    q.execute("""SELECT PurchaseID,PurchaseNumber,BillDate,SupplierName,PaymentMode,TotalAmount
                 FROM Purchases ORDER BY PurchaseID DESC""")
    rows=q.fetchall(); c.close()
    return render_template("purchase_history.html",purchases=rows)

def start_desktop():
    """Start Flask locally and show it in a bundled Qt desktop window."""
    import sys
    import threading
    from waitress import serve
    from PySide6.QtCore import QUrl
    from PySide6.QtGui import QIcon
    from PySide6.QtWidgets import QApplication, QMainWindow, QFileDialog, QMessageBox
    from PySide6.QtCore import Signal
    from PySide6.QtWebEngineCore import QWebEnginePage
    from PySide6.QtWebEngineWidgets import QWebEngineView
    import tempfile

    init_db()
    host, port = "127.0.0.1", 5000
    server = threading.Thread(
        target=lambda: serve(app, host=host, port=port, threads=8),
        daemon=True,
    )
    server.start()

    qt_app = QApplication(sys.argv)
    window = QMainWindow()
    window.setWindowTitle("PharmaDesk")
    icon_path = resource_path("assets", "pharmadesk.ico")
    if os.path.exists(icon_path):
        window.setWindowIcon(QIcon(icon_path))
    window.resize(1280, 820)
    window.setMinimumSize(960, 640)

    class PharmaDeskWebPage(QWebEnginePage):
        exportRequested = Signal(str)

        def acceptNavigationRequest(self, url, nav_type, is_main_frame):
            if url.scheme() == "pharmadesk":
                action = url.host()
                if action in ("pdf", "image"):
                    self.exportRequested.emit(action)
                return False
            return super().acceptNavigationRequest(url, nav_type, is_main_frame)

    browser = QWebEngineView()
    page = PharmaDeskWebPage(browser)
    browser.setPage(page)

    def export_invoice(action):
        if action == "pdf":
            target, _ = QFileDialog.getSaveFileName(
                window, "Save Invoice as PDF", "PharmaDesk-Invoice.pdf",
                "PDF Files (*.pdf)"
            )
            if not target:
                return
            if not target.lower().endswith(".pdf"):
                target += ".pdf"

            def pdf_done(path, success):
                try:
                    page.pdfPrintingFinished.disconnect(pdf_done)
                except (RuntimeError, TypeError):
                    pass
                if success:
                    QMessageBox.information(window, "PDF Saved", f"Invoice saved successfully:\\n{path}")
                else:
                    QMessageBox.warning(window, "PDF Error", "Could not create the PDF. Please try again.")
            page.pdfPrintingFinished.connect(pdf_done)
            page.printToPdf(target)

        elif action == "image":
            target, _ = QFileDialog.getSaveFileName(
                window, "Save Invoice as Image", "PharmaDesk-Invoice.png",
                "PNG Image (*.png)"
            )
            if not target:
                return
            if not target.lower().endswith(".png"):
                target += ".png"

            temp_pdf = tempfile.NamedTemporaryFile(prefix="pharmadesk_", suffix=".pdf", delete=False)
            temp_pdf_path = temp_pdf.name
            temp_pdf.close()

            def image_done(path, success):
                try:
                    page.pdfPrintingFinished.disconnect(image_done)
                except (RuntimeError, TypeError):
                    pass
                try:
                    if not success:
                        raise RuntimeError("PDF rendering failed")
                    import fitz
                    document = fitz.open(temp_pdf_path)
                    if document.page_count < 1:
                        raise RuntimeError("Invoice page is empty")
                    pix = document[0].get_pixmap(matrix=fitz.Matrix(2, 2), alpha=False)
                    pix.save(target)
                    document.close()
                    QMessageBox.information(window, "Image Saved", f"Invoice image saved successfully:\\n{target}")
                except Exception as exc:
                    QMessageBox.warning(window, "Image Error", f"Could not save invoice image:\\n{exc}")
                finally:
                    try:
                        os.remove(temp_pdf_path)
                    except OSError:
                        pass

            page.pdfPrintingFinished.connect(image_done)
            page.printToPdf(temp_pdf_path)

    page.exportRequested.connect(export_invoice)
    page.printRequested.connect(lambda: export_invoice("pdf"))
    browser.setUrl(QUrl(f"http://{host}:{port}"))
    window.setCentralWidget(browser)
    window.show()
    sys.exit(qt_app.exec())


if __name__ == "__main__":
    start_desktop()
