# ITAMS Installation Guide | Installation ও Setup নির্দেশিকা

এই Documentation-এ Windows Computer-এ Django IT Asset Management System (ITAMS) Download, Install, Database Configure এবং Run করার সম্পূর্ণ Step-by-Step Process দেখানো হয়েছে।

প্রতিটি Step-এ Command-এর পাশাপাশি কেন Command ব্যবহার করতে হবে এবং সেটি কী কাজ করে তা ব্যাখ্যা করা হয়েছে।

---

# 1. System Requirements | কী কী প্রয়োজন?

Project Install করার আগে Computer-এ প্রয়োজনীয় Software Install থাকতে হবে।

| Software | Version / Requirement | Purpose |
|---|---|---|
| Windows | Windows 10 / 11 | Operating System |
| Python | 3.14.6 | Backend Programming |
| Django | 5.2.19 | Web Framework |
| MySQL Server | MySQL 8.0 | Database |
| Pipenv | Latest compatible version | Virtual Environment ও Dependencies |
| Git | Latest | Repository Clone ও Version Control |
| Web Browser | Chrome / Edge / Firefox | Application ব্যবহার |

**কেন এগুলো প্রয়োজন?**

- Python দিয়ে Application-এর Backend Code চলে।
- Django দিয়ে Web Application তৈরি ও পরিচালিত হয়।
- MySQL-এ Employee, Asset, Assignment এবং অন্যান্য তথ্য সংরক্ষিত থাকে।
- Pipenv Project-এর আলাদা Python Environment এবং Dependencies পরিচালনা করে।
- GitHub থেকে Project Code Download করার জন্য Git প্রয়োজন।

---

# 2. Download the Project | Project Download

## Step 1: Git Install করুন

Computer-এ Git আগে থেকে Install না থাকলে Git-এর Official Website থেকে Download করুন।

Website: https://git-scm.com/downloads

Installation শেষ হলে PowerShell খুলে চালান:

```powershell
git --version
```

Expected Output:

```text
git version ...
```

Version দেখালে Git ঠিকভাবে Install হয়েছে।

## Step 2: Project Clone করুন

PowerShell খুলুন এবং যেখানে Project রাখতে চান সেখানে যান।

উদাহরণ:

```powershell
cd C:\Users\mdasi\Desktop
```

এবার GitHub Repository Clone করুন:

```powershell
git clone https://github.com/rakib2k6/Django-IT-Asset-Management-System.git
```

এই Command GitHub থেকে সম্পূর্ণ Project আপনার Computer-এ Download করবে।

## Step 3: Project Folder-এ প্রবেশ করুন

```powershell
cd Django-IT-Asset-Management-System
```

Project Files দেখতে:

```powershell
dir
```

আপনার Project-এর মধ্যে `manage.py`, `config`, `apps`, `templates` এবং `Pipfile`-এর মতো Files দেখতে পাবেন।

---

# 3. Install Python | Python Setup

## Step 1: Python Version Check

PowerShell-এ চালান:

```powershell
python --version
```

Expected Output:

```text
Python 3.14.6
```

Python Install না থাকলে Official Website থেকে Download করুন:

https://www.python.org/downloads/

Installation-এর সময় **Add Python to PATH** নির্বাচন করুন।

## Step 2: Python Package Manager Check

```powershell
python -m pip --version
```

এতে pip-এর Version দেখাবে।

`pip` হলো Python Package Installer। এর সাহায্যে Pipenv-এর মতো Python Package Install করা যায়।

---

# 4. Install Pipenv | Virtual Environment Setup

ITAMS Project-এ Pipenv ব্যবহার করা হয়েছে।

**Virtual Environment কী?**

Virtual Environment হলো Project-এর জন্য আলাদা Python Environment। এতে একটি Project-এর Package অন্য Project-এর Package-এর সঙ্গে Conflict করে না।

## Step 1: Pipenv Install করুন

```powershell
python -m pip install pipenv
```

## Step 2: Pipenv Version Check করুন

```powershell
pipenv --version
```

Version দেখালে Pipenv Install সফল হয়েছে।

## Step 3: Project Dependencies Install করুন

প্রথমে নিশ্চিত করুন আপনি Project Root Folder-এ আছেন, যেখানে `Pipfile` রয়েছে।

তারপর চালান:

```powershell
pipenv install
```

এই Command `Pipfile` এবং `Pipfile.lock` অনুযায়ী প্রয়োজনীয় Package Install করবে।

এই Project-এর প্রধান Dependencies:

- Django
- PyMySQL
- python-dotenv
- Pillow
- django-filter
- django-jazzmin
- OpenPyXL
- ReportLab

**প্রতিটি Package-এর কাজ:**

| Package | কাজ |
|---|---|
| Django | Backend Web Framework |
| PyMySQL | MySQL Database Connection |
| python-dotenv | `.env` থেকে Configuration পড়া |
| Pillow | Image Processing |
| django-filter | Data Filtering |
| django-jazzmin | Django Admin Interface Customization |
| OpenPyXL | Excel File তৈরি ও Export |
| ReportLab | PDF Report তৈরি |

## Step 4: Virtual Environment Activate করুন

```powershell
pipenv shell
```

Activate হলে Terminal Prompt-এর শুরুতে Environment Name দেখা যাবে।

উদাহরণ:

```text
(django_itams-xxxxx) C:\...\Django-IT-Asset-Management-System>
```

এখন থেকে এই Environment-এর ভিতরে Project-এর Command চালাতে পারবেন।

**Alternative:** Environment Activate না করে Command চালাতে চাইলে:

```powershell
pipenv run python manage.py check
```

---

# 5. MySQL Database Setup | Database তৈরি

ITAMS Project-এ MySQL Database ব্যবহার করা হয়েছে।

**কেন Database প্রয়োজন?**

Application-এর Employee, Asset, Assignment, Vendor, Maintenance, Helpdesk Ticket এবং অন্যান্য তথ্য Database-এ সংরক্ষণ করা হয়।

## Step 1: MySQL Server চালু করুন

Computer-এ MySQL Server Install থাকতে হবে।

MySQL Workbench অথবা MySQL Command Line Client ব্যবহার করতে পারেন।

## Step 2: MySQL-এ Login করুন

PowerShell থেকে:

```powershell
mysql -u root -p
```

এখানে `root` আপনার MySQL Username।

Password চাইলে MySQL Password দিন।

## Step 3: Database তৈরি করুন

MySQL Console-এ নিচের SQL Command চালান:

```sql
CREATE DATABASE django_itams_db
CHARACTER SET utf8mb4
COLLATE utf8mb4_0900_ai_ci;
```

Database তৈরি হয়েছে কি না যাচাই করুন:

```sql
SHOW DATABASES;
```

List-এ `django_itams_db` থাকলে Database তৈরি সফল হয়েছে।

MySQL Console থেকে বের হতে:

```sql
EXIT;
```

**Important:** MySQL Server-এর Port এবং Username/Password আপনার Computer-এর Configuration অনুযায়ী ব্যবহার করতে হবে।

---

# 6. Environment Configuration | .env File তৈরি

Django Project-এর গুরুত্বপূর্ণ Configuration `.env` File-এর মাধ্যমে পরিচালিত হয়।

**কেন `.env` প্রয়োজন?**

Database Credentials, Secret Key এবং Debug Configuration আলাদা File-এ রাখা যায়। ফলে এগুলো সরাসরি Python Source Code-এ লিখতে হয় না।

## Step 1: Project Root-এ `.env` তৈরি করুন

Project Root Folder-এ থাকতে হবে।

Command:

```powershell
notepad .env
```

Notepad নতুন File তৈরি করতে চাইলে Yes দিন।

## Step 2: Environment Variables লিখুন

```env
SECRET_KEY=your-django-secret-key
DEBUG=True
ALLOWED_HOSTS=127.0.0.1,localhost

DB_NAME=django_itams_db
DB_USER=root
DB_PASSWORD=your_mysql_password
DB_HOST=127.0.0.1
DB_PORT=3307
```

**প্রতিটি Variable-এর কাজ:**

| Variable | কাজ |
|---|---|
| SECRET_KEY | Django-এর Security-related Signing Key |
| DEBUG | Development Mode চালু বা বন্ধ করে |
| ALLOWED_HOSTS | কোন Host থেকে Application Access করা যাবে |
| DB_NAME | MySQL Database-এর নাম |
| DB_USER | MySQL Username |
| DB_PASSWORD | MySQL Password |
| DB_HOST | MySQL Server-এর Address |
| DB_PORT | MySQL Server-এর Port |

**নিজের Computer অনুযায়ী পরিবর্তন করুন:**

- `your-django-secret-key`-এর জায়গায় নিজের Secret Key দিন।
- `your_mysql_password`-এর জায়গায় MySQL Password দিন।
- MySQL অন্য Port-এ চললে `DB_PORT` পরিবর্তন করুন।

আপনার Development Configuration-এ MySQL Port `3307` ব্যবহার করা হয়েছে। অন্য Computer-এ Port আলাদা হতে পারে।

## Step 3: `.env` Save করুন

Notepad থেকে:

1. Ctrl + S চাপুন।
2. Notepad বন্ধ করুন।

**Security Note:** `.env` File কখনো GitHub-এ Upload বা Commit করবেন না। এটি Project-এর `.gitignore`-এ Excluded থাকা উচিত।

---

# 7. Database Migration | Database Tables তৈরি

Django Model থেকে Database Table তৈরি ও Update করার জন্য Migration ব্যবহার করা হয়।

## Step 1: Django System Check

Virtual Environment Activate থাকা অবস্থায়:

```powershell
python manage.py check
```

এই Command Project Configuration এবং Django Application-এর সাধারণ Error পরীক্ষা করে।

Expected Output:

```text
System check identified no issues (0 silenced).
```

## Step 2: Apply Migrations

```powershell
python manage.py migrate
```

এই Command Project-এর বিদ্যমান Migration Files অনুযায়ী MySQL Database-এ প্রয়োজনীয় Tables তৈরি করবে।

**Important:** Repository-তে Migration Files থাকলে নতুন করে `makemigrations` চালানোর প্রয়োজন নেই। নতুন Model পরিবর্তন করলে তখন `makemigrations` ব্যবহার করবেন।

## Step 3: Migration Status Check

```powershell
python manage.py showmigrations
```

Migration-এর পাশে `[X]` থাকলে সেটি Apply হয়েছে।

---

# 8. Create Super Administrator | Admin Account তৈরি

Application-এর Management এবং Administration পরিচালনার জন্য একটি Superuser তৈরি করতে হবে।

Command:

```powershell
python manage.py createsuperuser
```

এরপর Django চাইবে:

- Username
- Email Address
- Password
- Password Confirmation

প্রয়োজনীয় তথ্য দিয়ে Superuser তৈরি করুন।

**Superuser কেন প্রয়োজন?**

Super Administrator Application-এর Administration এবং User Permission Management পরিচালনা করতে পারবেন।

---

# 9. Run the Application | Application চালু করুন

সব Setup সম্পন্ন হলে Development Server চালু করুন।

Command:

```powershell
python manage.py runserver
```

Expected Output-এর উদাহরণ:

```text
Starting development server at http://127.0.0.1:8000/
```

এখন Browser খুলে নিচের Address-এ যান:

**Main Application:**

http://127.0.0.1:8000/

**Django Admin:**

http://127.0.0.1:8000/admin/

Superuser Credentials দিয়ে Login করুন।

Server বন্ধ করতে Terminal-এ:

```text
Ctrl + C
```

---

# 10. First-Time Application Setup | প্রথমবার ব্যবহার

Application প্রথমবার চালু করার পর নিচের Workflow অনুসরণ করতে পারেন।

1. Super Administrator Account দিয়ে Login করুন।
2. Dashboard খুলে Application Overview দেখুন।
3. User Management থেকে প্রয়োজনীয় User তৈরি করুন।
4. Permission অনুযায়ী Normal User-এর Access নির্ধারণ করুন।
5. Employee Management থেকে Employee Record তৈরি করুন।
6. Asset Management থেকে Asset Category এবং Asset Record তৈরি করুন।
7. Assignment Management থেকে Employee-কে Asset Assign করুন।
8. Helpdesk থেকে Support Ticket তৈরি ও পরিচালনা করুন।
9. Maintenance থেকে Asset Maintenance Record পরিচালনা করুন।
10. Vendor এবং Purchase Information সংরক্ষণ করুন।
11. Reports থেকে প্রয়োজনীয় Report তৈরি করুন।

প্রতিটি Module ব্যবহারের বিস্তারিত নিয়ম `USER_GUIDE.md`-এ দেওয়া হয়েছে।

---

# 11. Common Problems and Solutions | সাধারণ সমস্যা ও সমাধান

## Problem 1: Python Command Not Found

**সমস্যা:** Terminal-এ `python` Command কাজ করছে না।

**সমাধান:**

```powershell
py --version
```

Python Launcher কাজ করলে `py` দিয়ে Python Command চালাতে পারেন। প্রয়োজনে Python PATH Configuration ঠিক করুন।

## Problem 2: Pipenv Command Not Found

**সমস্যা:** `pipenv` Command পাওয়া যাচ্ছে না।

**সমাধান:**

```powershell
python -m pip install pipenv
```

তারপর নতুন PowerShell Window খুলে চেষ্টা করুন:

```powershell
pipenv --version
```

## Problem 3: MySQL Connection Error

**সমস্যা:** Django MySQL Database-এর সঙ্গে Connect করতে পারছে না।

**যাচাই করুন:**

1. MySQL Server চালু আছে কি না।
2. Database তৈরি হয়েছে কি না।
3. `.env`-এর Database Name সঠিক কি না।
4. Username এবং Password সঠিক কি না।
5. Port সঠিক কি না।

## Problem 4: Access Denied for MySQL User

**সমস্যা:** MySQL Username বা Password ভুল অথবা User-এর Database Access নেই।

**সমাধান:** MySQL Credentials যাচাই করুন এবং প্রয়োজনীয় Database Permission নিশ্চিত করুন।

## Problem 5: ModuleNotFoundError

**সমস্যা:** কোনো Python Package পাওয়া যাচ্ছে না।

**সমাধান:**

```powershell
pipenv install
```

Environment Activate করা আছে কি না যাচাই করুন।

## Problem 6: TemplateDoesNotExist

**সমস্যা:** Django কোনো HTML Template খুঁজে পাচ্ছে না।

**যাচাই করুন:**

1. Template File সঠিক Folder-এ আছে কি না।
2. Template Path সঠিক কি না।
3. Template Name এবং View-এর Render Path একই কি না।

## Problem 7: Port Already in Use

**সমস্যা:** Development Server-এর Port অন্য Process ব্যবহার করছে।

**সমাধান:**

```powershell
python manage.py runserver 8001
```

তারপর Browser-এ যান:

http://127.0.0.1:8001/

---

# 12. Useful Django Commands | প্রয়োজনীয় Command

| Command | কাজ |
|---|---|
| `python manage.py check` | Project Configuration পরীক্ষা |
| `python manage.py migrate` | Database Migration Apply |
| `python manage.py makemigrations` | Model Changes-এর Migration তৈরি |
| `python manage.py showmigrations` | Migration Status দেখা |
| `python manage.py createsuperuser` | Admin Account তৈরি |
| `python manage.py changepassword username` | User Password পরিবর্তন |
| `python manage.py runserver` | Development Server চালু |
| `python manage.py test` | Application Tests চালানো |
| `pipenv install` | Dependencies Install |
| `pipenv shell` | Virtual Environment Activate |
| `pipenv --venv` | Environment Location দেখা |

---

# 13. Installation Complete | Installation শেষ

উপরের সব Step সফলভাবে সম্পন্ন হলে ITAMS Application Local Computer-এ চালানোর জন্য প্রস্তুত।

**Installation Checklist:**

- [ ] Python Installed
- [ ] Git Installed
- [ ] Pipenv Installed
- [ ] Project Cloned
- [ ] Dependencies Installed
- [ ] MySQL Server Running
- [ ] Database Created
- [ ] `.env` Configured
- [ ] Migrations Applied
- [ ] Superuser Created
- [ ] Development Server Running
- [ ] Application Opened Successfully

**Next Documentation:** `USER_GUIDE.md` — Application-এর প্রতিটি Module কীভাবে ব্যবহার করতে হবে তার বিস্তারিত Step-by-Step নির্দেশিকা।