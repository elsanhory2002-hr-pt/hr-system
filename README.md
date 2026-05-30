# نظام شؤون الموظفين — Cloud Version

## النشر على Railway (مجاناً)

### الخطوة 1 — ارفع على GitHub
1. افتح github.com وأنشئ Repository جديد اسمه `hr-system`
2. ارفع كل الملفات من هذا المجلد

### الخطوة 2 — انشر على Railway
1. اذهب إلى railway.app
2. سجّل دخول بـ GitHub
3. New Project → Deploy from GitHub Repo
4. اختر `hr-system`

### الخطوة 3 — أضف PostgreSQL
1. في Railway Dashboard: Add Service → Database → PostgreSQL
2. Railway يربط DATABASE_URL تلقائياً

### الخطوة 4 — شغّل قاعدة البيانات
في Railway: Variables → أضف:
```
DATABASE_URL = (تلقائي من Railway)
```

### الروابط بعد النشر
- الرئيسية: https://your-app.railway.app
- API Docs: https://your-app.railway.app/docs
- Health: https://your-app.railway.app/api/health

### تسجيل الدخول
- المستخدم: admin
- كلمة المرور: admin123

## النشر على Render (بديل مجاني)
1. اذهب إلى render.com
2. New → Web Service → Connect GitHub
3. Build Command: `pip install -r requirements.txt`
4. Start Command: `uvicorn main:app --host 0.0.0.0 --port $PORT`
5. أضف PostgreSQL Database من Render Dashboard
