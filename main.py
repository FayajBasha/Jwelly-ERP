from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
import mysql.connector

app = FastAPI()

# ---------------- CORS (React Connection) ----------------
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# =========================================================
#                DATABASE CONNECTIONS
# =========================================================

# -------- LOGIN DATABASE (register/login) --------
auth_db = mysql.connector.connect(
    host="localhost",
    user="root",
    password="root123",   # <-- your mysql password
    database="registered_users"
)

auth_cursor = auth_db.cursor(dictionary=True)

# -------- ERP DATABASE (billing/customers) --------
erp_db = mysql.connector.connect(
    host="localhost",
    user="root",
    password="root123",   # same password
    database="gold_erp"
)

erp_cursor = erp_db.cursor(dictionary=True)


# =========================================================
#                     REGISTER API
# =========================================================
@app.post("/register")
def register(data: dict):

    name = data["name"]
    email = data["email"]
    password = data["password"]

    # check existing
    query = "SELECT * FROM users WHERE email=%s"
    auth_cursor.execute(query, (email,))
    existing = auth_cursor.fetchone()

    if existing:
        return {"status": "exists"}

    # insert
    insert_query = "INSERT INTO users(name,email,password) VALUES(%s,%s,%s)"
    auth_cursor.execute(insert_query, (name,email,password))
    auth_db.commit()

    return {"status":"registered"}


# =========================================================
#                     LOGIN API
# =========================================================
@app.post("/login")
def login(data: dict):

    email = data["email"]
    password = data["password"]

    query = "SELECT * FROM users WHERE email=%s AND password=%s"
    auth_cursor.execute(query,(email,password))
    user = auth_cursor.fetchone()

    if user:
        return {
            "status":"success",
            "name": user["name"]
        }

    return {"status":"invalid"}


# =========================================================
#               CUSTOMER LOOKUP (AUTO FILL)
# =========================================================
@app.get("/customer/{phone}")
def get_customer(phone: str):

    query = "SELECT * FROM customers WHERE phone=%s"
    erp_cursor.execute(query,(phone,))
    user = erp_cursor.fetchone()

    if user:
        return {
            "found":True,
            "customer":{
                "name":user["name"],
                "address":user["address"]
            }
        }

    return {"found":False}


# =========================================================
#           CREATE CUSTOMER (AUTO SAVE NEW CUSTOMER)
# =========================================================
@app.post("/customer")
def create_customer(data: dict):

    name = data["name"]
    phone = data["phone"]
    address = data["address"]

    # check already exists
    check_query = "SELECT * FROM customers WHERE phone=%s"
    erp_cursor.execute(check_query,(phone,))
    existing = erp_cursor.fetchone()

    if existing:
        return {"status":"exists"}

    # insert new customer
    insert_query = "INSERT INTO customers(name,phone,address) VALUES(%s,%s,%s)"
    erp_cursor.execute(insert_query,(name,phone,address))
    erp_db.commit()

    return {"status":"created"}

@app.post("/create-bill")
def create_bill(data: dict):

    phone = data["phone"]
    items = data["items"]
    total_amount = data["total"]

    # get customer id
    query = "SELECT customer_id FROM customers WHERE phone=%s"
    erp_cursor.execute(query,(phone,))
    customer = erp_cursor.fetchone()

    if not customer:
        return {"status":"customer_not_found"}

    customer_id = customer["customer_id"]

    # create bill
    bill_query = "INSERT INTO bills(customer_id,total_amount) VALUES(%s,%s)"
    erp_cursor.execute(bill_query,(customer_id,total_amount))
    erp_db.commit()

    bill_id = erp_cursor.lastrowid

    # insert items
    for item in items:
        item_query = """INSERT INTO bill_items
        (bill_id,item_name,weight,gold_rate,making_charge,item_total)
        VALUES(%s,%s,%s,%s,%s,%s)"""

        erp_cursor.execute(item_query,(
            bill_id,
            item["name"],
            item["weight"],
            item["rate"],
            item["making"],
            item["total"]
        ))

    erp_db.commit()

    return {"status":"bill_saved","bill_id":bill_id}