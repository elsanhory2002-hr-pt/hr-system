"""
نظام شؤون الموظفين — Cloud Version
يعمل على Railway / Render / أي سيرفر سحابي
يدعم PostgreSQL و SQLite تلقائياً
"""
import os, io, shutil, logging
from datetime import datetime, timedelta
from fastapi import FastAPI, Depends, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, StreamingResponse
from contextlib import asynccontextmanager

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# ── اكتشاف قاعدة البيانات تلقائياً ──────────────────────────
DATABASE_URL = os.environ.get("DATABASE_URL", "")
USE_POSTGRES  = bool(DATABASE_URL)

if USE_POSTGRES:
    # Railway / Render يضعون DATABASE_URL تلقائياً
    if DATABASE_URL.startswith("postgres://"):
        DATABASE_URL = DATABASE_URL.replace("postgres://", "postgresql://", 1)
    from sqlalchemy import create_engine, text
    from sqlalchemy.orm import sessionmaker
    engine = create_engine(DATABASE_URL, pool_pre_ping=True, pool_size=5)
    SessionLocal = sessionmaker(bind=engine)
    logger.info("✅ Using PostgreSQL")
else:
    import sqlite3
    DB_FILE = "hr_cloud.db"
    logger.info("✅ Using SQLite")

# ── تهيئة قاعدة البيانات ─────────────────────────────────────
def init_db():
    if USE_POSTGRES:
        init_postgres()
    else:
        init_sqlite()

def init_postgres():
    with engine.connect() as conn:
        conn.execute(text("""
        CREATE TABLE IF NOT EXISTS employees (
            emp_id TEXT PRIMARY KEY, emp_name TEXT NOT NULL,
            national_id TEXT, department TEXT, job TEXT, actual_job TEXT,
            nationality TEXT, gender TEXT, birth_date TEXT, hire_date TEXT,
            mobile_number TEXT, email_address TEXT, governorate TEXT,
            home_address TEXT, basic_salary NUMERIC DEFAULT 0,
            housing_allowance NUMERIC DEFAULT 0,
            transportation_allowance NUMERIC DEFAULT 0,
            insurance_number TEXT, employee_status TEXT DEFAULT 'نشط',
            notes TEXT, created_at TIMESTAMP DEFAULT NOW()
        );
        CREATE TABLE IF NOT EXISTS contracts (
            contract_id SERIAL PRIMARY KEY, emp_id TEXT,
            contract_type TEXT, contractual_job TEXT, actual_job TEXT,
            project TEXT, start_date TEXT, end_date TEXT,
            basic_salary NUMERIC DEFAULT 0, status TEXT DEFAULT 'نشط'
        );
        CREATE TABLE IF NOT EXISTS payroll (
            payroll_id SERIAL PRIMARY KEY, emp_id TEXT,
            period_start TEXT, period_end TEXT,
            basic_salary NUMERIC DEFAULT 0, housing NUMERIC DEFAULT 0,
            transport NUMERIC DEFAULT 0, bonus NUMERIC DEFAULT 0,
            ins_deduct NUMERIC DEFAULT 0, other_deduct NUMERIC DEFAULT 0,
            net_salary NUMERIC DEFAULT 0, status TEXT DEFAULT 'مسودة'
        );
        CREATE TABLE IF NOT EXISTS documents (
            doc_id SERIAL PRIMARY KEY, emp_id TEXT,
            doc_type TEXT, doc_number TEXT, issue_date TEXT,
            expiry_date TEXT, issue_place TEXT, is_active BOOLEAN DEFAULT TRUE
        );
        CREATE TABLE IF NOT EXISTS leaves (
            leave_id SERIAL PRIMARY KEY, emp_id TEXT,
            leave_type TEXT, start_date TEXT, end_date TEXT,
            days_count INTEGER, status TEXT DEFAULT 'قيد الانتظار'
        );
        CREATE TABLE IF NOT EXISTS projects (
            project_id SERIAL PRIMARY KEY, project_code TEXT UNIQUE,
            project_name TEXT, governorate TEXT, address TEXT,
            start_date TEXT, end_date TEXT, status TEXT DEFAULT 'جاري'
        );
        CREATE TABLE IF NOT EXISTS insurance (
            ins_id SERIAL PRIMARY KEY, emp_id TEXT,
            ins_number TEXT UNIQUE, enrollment_date TEXT,
            renewal_date TEXT, ins_class TEXT,
            monthly NUMERIC DEFAULT 0, status TEXT DEFAULT 'نشط'
        );
        CREATE TABLE IF NOT EXISTS users (
            user_id SERIAL PRIMARY KEY, user_name TEXT,
            login_name TEXT UNIQUE, password TEXT,
            role TEXT DEFAULT 'hr_manager', is_active BOOLEAN DEFAULT TRUE
        );
        """))
        conn.commit()

        # بيانات أولية
        count = conn.execute(text("SELECT COUNT(*) FROM employees")).scalar()
        if count == 0:
            _insert_sample_data_postgres(conn)
            conn.commit()

def _insert_sample_data_postgres(conn):
    conn.execute(text("INSERT INTO users (user_name,login_name,password,role) VALUES ('مدير النظام','admin','admin123','super_admin') ON CONFLICT DO NOTHING;"))
    emps = [
        ('EMP-00001','محمد أحمد','29803150105432','الموارد البشرية','مدير HR','مدير HR','مصري','ذكر','1985-03-15','2018-01-10','01012345678','m@co.com','القاهرة','15 شارع النيل',15000,4500,500,'INS-001','نشط'),
        ('EMP-00002','فاطمة محمود','30107220102156','المالية','محاسب','محاسب أول','مصري','أنثى','1990-07-22','2019-05-01','01198765432','f@co.com','الجيزة','22 شارع فيصل',12000,3000,500,'INS-002','نشط'),
        ('EMP-00003','أحمد علي','1082345678','الهندسة','مهندس','مهندس مشروع','سعودي','ذكر','1982-11-08','2015-09-15','01055512345','a@co.com','القاهرة','8 مدينة نصر',18000,5000,1000,'INS-003','نشط'),
        ('EMP-00004','سارة حسن','30302280201478','تقنية المعلومات','مطور','مطور أول','مصري','أنثى','1993-02-28','2020-03-01','01244456789','s@co.com','الإسكندرية','5 الكورنيش',14000,3500,500,'INS-004','نشط'),
        ('EMP-00005','خالد إبراهيم','9805321','الهندسة','مدير مشاريع','مدير مشاريع','أردني','ذكر','1978-06-10','2010-04-20','01077789012','k@co.com','الجيزة','10 الدقي',22000,6000,1000,'INS-005','نشط'),
    ]
    for e in emps:
        conn.execute(text("""INSERT INTO employees
            (emp_id,emp_name,national_id,department,job,actual_job,nationality,gender,
             birth_date,hire_date,mobile_number,email_address,governorate,home_address,
             basic_salary,housing_allowance,transportation_allowance,insurance_number,employee_status)
            VALUES (:a,:b,:c,:d,:e,:f,:g,:h,:i,:j,:k,:l,:m,:n,:o,:p,:q,:r,:s)
            ON CONFLICT DO NOTHING"""),
            dict(a=e[0],b=e[1],c=e[2],d=e[3],e=e[4],f=e[5],g=e[6],h=e[7],
                 i=e[8],j=e[9],k=e[10],l=e[11],m=e[12],n=e[13],
                 o=e[14],p=e[15],q=e[16],r=e[17],s=e[18]))

    payrolls = [
        ('EMP-00001','2025-05-01','2025-05-31',15000,4500,500,1000,1500,0,19500,'مصروف'),
        ('EMP-00002','2025-05-01','2025-05-31',12000,3000,500,0,1200,0,14300,'مصروف'),
        ('EMP-00003','2025-05-01','2025-05-31',18000,5000,1000,2000,1800,0,24200,'مصروف'),
        ('EMP-00004','2025-05-01','2025-05-31',14000,3500,500,0,1400,0,16600,'مصروف'),
        ('EMP-00005','2025-05-01','2025-05-31',22000,6000,1000,3000,2200,0,29800,'مصروف'),
    ]
    for p in payrolls:
        conn.execute(text("""INSERT INTO payroll
            (emp_id,period_start,period_end,basic_salary,housing,transport,
             bonus,ins_deduct,other_deduct,net_salary,status)
            VALUES (:a,:b,:c,:d,:e,:f,:g,:h,:i,:j,:k)"""),
            dict(a=p[0],b=p[1],c=p[2],d=p[3],e=p[4],f=p[5],g=p[6],h=p[7],i=p[8],j=p[9],k=p[10]))

    docs = [
        ('EMP-00001','جواز السفر','A12345678','2022-03-10','2027-03-09','مصر'),
        ('EMP-00002','جواز السفر','B98765432','2021-07-05','2026-07-04','مصر'),
        ('EMP-00003','جواز السفر','G55512345','2020-11-20','2025-06-15','السعودية'),
        ('EMP-00004','جواز السفر','A44456789','2023-01-15','2028-01-14','مصر'),
        ('EMP-00005','جواز السفر','J77789012','2019-06-10','2024-06-09','الأردن'),
    ]
    for d in docs:
        conn.execute(text("""INSERT INTO documents
            (emp_id,doc_type,doc_number,issue_date,expiry_date,issue_place)
            VALUES (:a,:b,:c,:d,:e,:f)"""),
            dict(a=d[0],b=d[1],c=d[2],d=d[3],e=d[4],f=d[5]))

    projects = [
        ('PRJ-001','مجمع سكني المعادي','القاهرة','المعادي','2023-01-01','2025-12-31','جاري'),
        ('PRJ-002','محطة معالجة مياه','الجيزة','أكتوبر','2022-06-01','2025-05-31','جاري'),
        ('PRJ-003','طريق دائري','الإسكندرية','المنطقة الغربية','2024-03-01','2026-02-28','جاري'),
    ]
    for p in projects:
        conn.execute(text("""INSERT INTO projects
            (project_code,project_name,governorate,address,start_date,end_date,status)
            VALUES (:a,:b,:c,:d,:e,:f,:g) ON CONFLICT DO NOTHING"""),
            dict(a=p[0],b=p[1],c=p[2],d=p[3],e=p[4],f=p[5],g=p[6]))

def init_sqlite():
    import sqlite3
    conn = sqlite3.connect(DB_FILE)
    conn.executescript("""
    CREATE TABLE IF NOT EXISTS employees (
        emp_id TEXT PRIMARY KEY, emp_name TEXT NOT NULL,
        national_id TEXT, department TEXT, job TEXT, actual_job TEXT,
        nationality TEXT, gender TEXT, birth_date TEXT, hire_date TEXT,
        mobile_number TEXT, email_address TEXT, governorate TEXT,
        home_address TEXT, basic_salary REAL DEFAULT 0,
        housing_allowance REAL DEFAULT 0, transportation_allowance REAL DEFAULT 0,
        insurance_number TEXT, employee_status TEXT DEFAULT 'نشط', notes TEXT
    );
    CREATE TABLE IF NOT EXISTS contracts (
        contract_id INTEGER PRIMARY KEY AUTOINCREMENT, emp_id TEXT,
        contract_type TEXT, contractual_job TEXT, actual_job TEXT,
        project TEXT, start_date TEXT, end_date TEXT,
        basic_salary REAL DEFAULT 0, status TEXT DEFAULT 'نشط'
    );
    CREATE TABLE IF NOT EXISTS payroll (
        payroll_id INTEGER PRIMARY KEY AUTOINCREMENT, emp_id TEXT,
        period_start TEXT, period_end TEXT,
        basic_salary REAL DEFAULT 0, housing REAL DEFAULT 0,
        transport REAL DEFAULT 0, bonus REAL DEFAULT 0,
        ins_deduct REAL DEFAULT 0, other_deduct REAL DEFAULT 0,
        net_salary REAL DEFAULT 0, status TEXT DEFAULT 'مسودة'
    );
    CREATE TABLE IF NOT EXISTS documents (
        doc_id INTEGER PRIMARY KEY AUTOINCREMENT, emp_id TEXT,
        doc_type TEXT, doc_number TEXT, issue_date TEXT,
        expiry_date TEXT, issue_place TEXT, is_active INTEGER DEFAULT 1
    );
    CREATE TABLE IF NOT EXISTS leaves (
        leave_id INTEGER PRIMARY KEY AUTOINCREMENT, emp_id TEXT,
        leave_type TEXT, start_date TEXT, end_date TEXT,
        days_count INTEGER, status TEXT DEFAULT 'قيد الانتظار'
    );
    CREATE TABLE IF NOT EXISTS projects (
        project_id INTEGER PRIMARY KEY AUTOINCREMENT,
        project_code TEXT UNIQUE, project_name TEXT,
        governorate TEXT, address TEXT,
        start_date TEXT, end_date TEXT, status TEXT DEFAULT 'جاري'
    );
    CREATE TABLE IF NOT EXISTS insurance (
        ins_id INTEGER PRIMARY KEY AUTOINCREMENT, emp_id TEXT,
        ins_number TEXT UNIQUE, enrollment_date TEXT,
        renewal_date TEXT, ins_class TEXT,
        monthly REAL DEFAULT 0, status TEXT DEFAULT 'نشط'
    );
    CREATE TABLE IF NOT EXISTS users (
        user_id INTEGER PRIMARY KEY AUTOINCREMENT, user_name TEXT,
        login_name TEXT UNIQUE, password TEXT,
        role TEXT DEFAULT 'hr_manager', is_active INTEGER DEFAULT 1
    );
    """)
    if conn.execute("SELECT COUNT(*) FROM employees").fetchone()[0] == 0:
        conn.execute("INSERT OR IGNORE INTO users VALUES (1,'مدير النظام','admin','admin123','super_admin',1)")
        conn.executemany("INSERT INTO employees VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,NULL)", [
            ('EMP-00001','محمد أحمد','29803150105432','الموارد البشرية','مدير HR','مدير HR','مصري','ذكر','1985-03-15','2018-01-10','01012345678','m@co.com','القاهرة','15 شارع النيل',15000,4500,500,'INS-001','نشط'),
            ('EMP-00002','فاطمة محمود','30107220102156','المالية','محاسب','محاسب أول','مصري','أنثى','1990-07-22','2019-05-01','01198765432','f@co.com','الجيزة','22 شارع فيصل',12000,3000,500,'INS-002','نشط'),
            ('EMP-00003','أحمد علي','1082345678','الهندسة','مهندس','مهندس مشروع','سعودي','ذكر','1982-11-08','2015-09-15','01055512345','a@co.com','القاهرة','8 مدينة نصر',18000,5000,1000,'INS-003','نشط'),
            ('EMP-00004','سارة حسن','30302280201478','تقنية المعلومات','مطور','مطور أول','مصري','أنثى','1993-02-28','2020-03-01','01244456789','s@co.com','الإسكندرية','5 الكورنيش',14000,3500,500,'INS-004','نشط'),
            ('EMP-00005','خالد إبراهيم','9805321','الهندسة','مدير مشاريع','مدير مشاريع','أردني','ذكر','1978-06-10','2010-04-20','01077789012','k@co.com','الجيزة','10 الدقي',22000,6000,1000,'INS-005','نشط'),
        ])
        conn.executemany("INSERT INTO payroll (emp_id,period_start,period_end,basic_salary,housing,transport,bonus,ins_deduct,other_deduct,net_salary,status) VALUES (?,?,?,?,?,?,?,?,?,?,?)", [
            ('EMP-00001','2025-05-01','2025-05-31',15000,4500,500,1000,1500,0,19500,'مصروف'),
            ('EMP-00002','2025-05-01','2025-05-31',12000,3000,500,0,1200,0,14300,'مصروف'),
            ('EMP-00003','2025-05-01','2025-05-31',18000,5000,1000,2000,1800,0,24200,'مصروف'),
            ('EMP-00004','2025-05-01','2025-05-31',14000,3500,500,0,1400,0,16600,'مصروف'),
            ('EMP-00005','2025-05-01','2025-05-31',22000,6000,1000,3000,2200,0,29800,'مصروف'),
        ])
        conn.executemany("INSERT INTO documents (emp_id,doc_type,doc_number,issue_date,expiry_date,issue_place) VALUES (?,?,?,?,?,?)", [
            ('EMP-00001','جواز السفر','A12345678','2022-03-10','2027-03-09','مصر'),
            ('EMP-00002','جواز السفر','B98765432','2021-07-05','2026-07-04','مصر'),
            ('EMP-00003','جواز السفر','G55512345','2020-11-20','2025-06-15','السعودية'),
            ('EMP-00004','جواز السفر','A44456789','2023-01-15','2028-01-14','مصر'),
            ('EMP-00005','جواز السفر','J77789012','2019-06-10','2024-06-09','الأردن'),
        ])
        conn.executemany("INSERT INTO projects (project_code,project_name,governorate,address,start_date,end_date,status) VALUES (?,?,?,?,?,?,?)", [
            ('PRJ-001','مجمع سكني المعادي','القاهرة','المعادي','2023-01-01','2025-12-31','جاري'),
            ('PRJ-002','محطة معالجة مياه','الجيزة','أكتوبر','2022-06-01','2025-05-31','جاري'),
            ('PRJ-003','طريق دائري','الإسكندرية','الغربية','2024-03-01','2026-02-28','جاري'),
        ])
    conn.commit(); conn.close()

# ── FastAPI App ───────────────────────────────────────────────
@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    logger.info(f"✅ HR System started — DB: {'PostgreSQL' if USE_POSTGRES else 'SQLite'}")
    yield

app = FastAPI(title="نظام شؤون الموظفين", version="2.0.0", lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

# ── DB Helper ─────────────────────────────────────────────────
def query(sql, params=None):
    if USE_POSTGRES:
        with engine.connect() as conn:
            r = conn.execute(text(sql), params or {})
            return [dict(row._mapping) for row in r]
    else:
        import sqlite3
        conn = sqlite3.connect(DB_FILE)
        conn.row_factory = sqlite3.Row
        r = conn.execute(sql, params or [])
        rows = [dict(row) for row in r]
        conn.close()
        return rows

def execute(sql, params=None):
    if USE_POSTGRES:
        with engine.begin() as conn:
            conn.execute(text(sql), params or {})
    else:
        import sqlite3
        conn = sqlite3.connect(DB_FILE)
        conn.execute(sql, params or [])
        conn.commit(); conn.close()

# ── APIs ──────────────────────────────────────────────────────

@app.get("/")
def root():
    return {"system":"نظام شؤون الموظفين","version":"2.0.0",
            "status":"يعمل ✅","database":"PostgreSQL ✅" if USE_POSTGRES else "SQLite ✅",
            "docs":"/docs","time":datetime.now().isoformat()}

@app.get("/api/health")
def health():
    return {"status":"healthy",
            "database":f"متصل ✅ ({'PostgreSQL' if USE_POSTGRES else 'SQLite'})",
            "time":datetime.now().isoformat()}

@app.post("/api/auth/login")
def login(data: dict):
    if USE_POSTGRES:
        rows = query("SELECT * FROM users WHERE login_name=:l AND is_active=true",{"l":data.get("login_name")})
    else:
        rows = query("SELECT * FROM users WHERE login_name=? AND is_active=1",[data.get("login_name")])
    if not rows or rows[0]["password"] != data.get("password"):
        return JSONResponse({"error":"اسم المستخدم أو كلمة المرور غير صحيحة"},401)
    u = rows[0]
    return {"access_token":f"token_{u['user_id']}_{u['role']}",
            "user":{"user_id":u["user_id"],"user_name":u["user_name"],"role":u["role"]}}

@app.get("/api/employees")
def get_employees(search:str=None, dept:str=None, status:str=None):
    if USE_POSTGRES:
        sql = "SELECT * FROM employees WHERE 1=1"
        if search: sql += f" AND (emp_name ILIKE '%{search}%' OR emp_id ILIKE '%{search}%')"
        if dept:   sql += f" AND department='{dept}'"
        if status: sql += f" AND employee_status='{status}'"
    else:
        sql = "SELECT * FROM employees WHERE 1=1"
        if search: sql += f" AND (emp_name LIKE '%{search}%' OR emp_id LIKE '%{search}%')"
        if dept:   sql += f" AND department='{dept}'"
        if status: sql += f" AND employee_status='{status}'"
    rows = query(sql)
    return {"total":len(rows),"data":rows}

@app.get("/api/employees/{emp_id}")
def get_employee(emp_id:str):
    if USE_POSTGRES:
        emps = query("SELECT * FROM employees WHERE emp_id=:id",{"id":emp_id})
        docs = query("SELECT * FROM documents WHERE emp_id=:id AND is_active=true",{"id":emp_id})
        cont = query("SELECT * FROM contracts WHERE emp_id=:id ORDER BY contract_id DESC LIMIT 1",{"id":emp_id})
        pay  = query("SELECT * FROM payroll WHERE emp_id=:id ORDER BY payroll_id DESC LIMIT 1",{"id":emp_id})
        ins  = query("SELECT * FROM insurance WHERE emp_id=:id",{"id":emp_id})
    else:
        emps = query("SELECT * FROM employees WHERE emp_id=?",[emp_id])
        docs = query("SELECT * FROM documents WHERE emp_id=? AND is_active=1",[emp_id])
        cont = query("SELECT * FROM contracts WHERE emp_id=? ORDER BY contract_id DESC LIMIT 1",[emp_id])
        pay  = query("SELECT * FROM payroll WHERE emp_id=? ORDER BY payroll_id DESC LIMIT 1",[emp_id])
        ins  = query("SELECT * FROM insurance WHERE emp_id=?",[emp_id])
    if not emps: return JSONResponse({"error":"غير موجود"},404)
    return {"employee":emps[0],"documents":docs,"contract":cont[0] if cont else None,
            "payroll":pay[0] if pay else None,"insurance":ins[0] if ins else None}

@app.post("/api/employees")
def add_employee(data:dict):
    if USE_POSTGRES:
        existing = query("SELECT 1 FROM employees WHERE emp_id=:id",{"id":data.get("emp_id")})
    else:
        existing = query("SELECT 1 FROM employees WHERE emp_id=?",[data.get("emp_id")])
    if existing: return JSONResponse({"error":"رقم الموظف موجود مسبقاً"},400)
    cols = ", ".join(data.keys())
    if USE_POSTGRES:
        vals = ", ".join([f":{k}" for k in data.keys()])
        execute(f"INSERT INTO employees ({cols}) VALUES ({vals})", data)
    else:
        vals = ", ".join(["?" for _ in data])
        execute(f"INSERT INTO employees ({cols}) VALUES ({vals})", list(data.values()))
    return {"message":"تم إضافة الموظف بنجاح ✅","emp_id":data.get("emp_id")}

@app.put("/api/employees/{emp_id}")
def update_employee(emp_id:str, data:dict):
    data.pop("emp_id", None)
    if USE_POSTGRES:
        sets = ", ".join([f"{k}=:{k}" for k in data.keys()])
        data["emp_id_val"] = emp_id
        execute(f"UPDATE employees SET {sets} WHERE emp_id=:emp_id_val", data)
    else:
        sets = ", ".join([f"{k}=?" for k in data.keys()])
        execute(f"UPDATE employees SET {sets} WHERE emp_id=?", [*data.values(), emp_id])
    return {"message":"تم التحديث بنجاح ✅"}

@app.get("/api/stats")
def get_stats():
    total  = query("SELECT COUNT(*) as c FROM employees")[0]["c"]
    if USE_POSTGRES:
        active = query("SELECT COUNT(*) as c FROM employees WHERE employee_status='نشط'")[0]["c"]
        depts  = query("SELECT department, COUNT(*) as cnt FROM employees GROUP BY department")
        sal    = query("SELECT SUM(net_salary) as s FROM payroll")[0]["s"]
        alerts = query("""SELECT d.emp_id, e.emp_name, d.doc_type, d.expiry_date,
                         (d.expiry_date::date - CURRENT_DATE) as days_left
                         FROM documents d JOIN employees e ON d.emp_id=e.emp_id
                         WHERE d.is_active=true AND d.expiry_date IS NOT NULL
                         AND (d.expiry_date::date - CURRENT_DATE) <= 90
                         ORDER BY days_left""")
    else:
        active = query("SELECT COUNT(*) as c FROM employees WHERE employee_status='نشط'")[0]["c"]
        depts  = query("SELECT department, COUNT(*) as cnt FROM employees GROUP BY department")
        sal    = query("SELECT SUM(net_salary) as s FROM payroll")[0]["s"]
        alerts = query("""SELECT d.emp_id, e.emp_name, d.doc_type, d.expiry_date,
                         CAST(julianday(d.expiry_date)-julianday('now') AS INTEGER) as days_left
                         FROM documents d JOIN employees e ON d.emp_id=e.emp_id
                         WHERE d.is_active=1 AND d.expiry_date IS NOT NULL
                         AND julianday(d.expiry_date)-julianday('now')<=90
                         ORDER BY days_left""")
    return {"total":total,"active":active,"total_salary":float(sal or 0),
            "by_dept":depts,"alerts":alerts}

@app.get("/api/payroll")
def get_payroll():
    rows = query("""SELECT p.*, e.emp_name, e.department FROM payroll p
                    JOIN employees e ON p.emp_id=e.emp_id ORDER BY p.period_start DESC""")
    return {"data":rows}

@app.get("/api/documents")
def get_documents():
    if USE_POSTGRES:
        rows = query("SELECT d.*, e.emp_name FROM documents d JOIN employees e ON d.emp_id=e.emp_id WHERE d.is_active=true")
    else:
        rows = query("SELECT d.*, e.emp_name FROM documents d JOIN employees e ON d.emp_id=e.emp_id WHERE d.is_active=1")
    return {"data":rows}

@app.get("/api/contracts")
def get_contracts():
    rows = query("SELECT c.*, e.emp_name FROM contracts c JOIN employees e ON c.emp_id=e.emp_id")
    return {"data":rows}

@app.get("/api/leaves")
def get_leaves():
    rows = query("SELECT l.*, e.emp_name FROM leaves l JOIN employees e ON l.emp_id=e.emp_id ORDER BY l.leave_id DESC")
    return {"data":rows}

@app.post("/api/leaves")
def add_leave(data:dict):
    if USE_POSTGRES:
        execute("INSERT INTO leaves (emp_id,leave_type,start_date,end_date,days_count,status) VALUES (:a,:b,:c,:d,:e,:f)",
                {"a":data["emp_id"],"b":data["leave_type"],"c":data["start_date"],"d":data["end_date"],"e":data.get("days_count",0),"f":"قيد الانتظار"})
    else:
        execute("INSERT INTO leaves (emp_id,leave_type,start_date,end_date,days_count,status) VALUES (?,?,?,?,?,?)",
                [data["emp_id"],data["leave_type"],data["start_date"],data["end_date"],data.get("days_count",0),"قيد الانتظار"])
    return {"message":"تم إضافة طلب الإجازة ✅"}

@app.get("/api/projects")
def get_projects():
    return {"data": query("SELECT * FROM projects")}

@app.get("/api/insurance")
def get_insurance():
    rows = query("SELECT i.*, e.emp_name FROM insurance i JOIN employees e ON i.emp_id=e.emp_id")
    return {"data":rows}

@app.get("/api/export/employees")
def export_employees():
    import openpyxl
    from openpyxl.styles import Font, PatternFill, Alignment
    emps = query("SELECT * FROM employees")
    wb = openpyxl.Workbook()
    ws = wb.active; ws.title = "الموظفون"; ws.sheet_view.rightToLeft = True
    hdrs = ["رقم SAP","الاسم","الجنسية","القسم","الوظيفة","الهاتف","تاريخ التعيين","الحالة"]
    for i,h in enumerate(hdrs,1):
        c = ws.cell(row=1,column=i,value=h)
        c.font = Font(bold=True,color="FFFFFF"); c.fill = PatternFill("solid",fgColor="1F3864")
        c.alignment = Alignment(horizontal="center")
    for r,e in enumerate(emps,2):
        for i,v in enumerate([e.get("emp_id"),e.get("emp_name"),e.get("nationality"),
                               e.get("department"),e.get("actual_job"),
                               e.get("mobile_number"),e.get("hire_date"),e.get("employee_status")],1):
            ws.cell(row=r,column=i,value=v)
    buf = io.BytesIO(); wb.save(buf); buf.seek(0)
    return StreamingResponse(buf,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition":"attachment; filename=employees.xlsx"})

@app.post("/api/backup/create")
def create_backup():
    if not USE_POSTGRES:
        os.makedirs("backups",exist_ok=True)
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        f  = f"backups/hr_backup_{ts}.db"
        shutil.copy2(DB_FILE, f)
        return {"message":"✅ تم إنشاء النسخة الاحتياطية","file":f}
    return {"message":"✅ PostgreSQL على Railway يعمل نسخ احتياطية تلقائية","info":"راجع Railway Dashboard"}

@app.get("/api/backup/list")
def list_backups():
    if not USE_POSTGRES and os.path.exists("backups"):
        files = [{"file":f,"size_kb":round(os.path.getsize(f"backups/{f}")/1024,1)}
                 for f in sorted(os.listdir("backups"),reverse=True) if f.endswith(".db")]
        return {"backups":files,"total":len(files)}
    return {"backups":[],"total":0,"note":"PostgreSQL — نسخ تلقائية في Railway Dashboard"}
