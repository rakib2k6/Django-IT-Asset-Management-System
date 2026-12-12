# Django IT Asset Management System (ITAMS)

**Django IT Asset Management System (ITAMS)** একটি Web-Based IT Asset Management Application। এই সিস্টেমের মাধ্যমে একটি প্রতিষ্ঠানের Employee, IT Assets এবং Asset Assignment সহজে পরিচালনা ও পর্যবেক্ষণ করা যায়।

এই Project তৈরি করা হয়েছে Python, Django, MySQL এবং Bootstrap 5 ব্যবহার করে।

---

## Project Overview

IT Asset Management System-এর মূল উদ্দেশ্য হলো প্রতিষ্ঠানের IT Equipment যেমন Laptop, Desktop, Monitor, Printer এবং Networking Devices-এর তথ্য সংরক্ষণ, পরিচালনা এবং Employee-দের মধ্যে Asset Assignment ট্র্যাক করা।

Dashboard থেকে গুরুত্বপূর্ণ তথ্য এবং Asset-এর বর্তমান অবস্থা সহজে দেখা যায়।

## Features

### 1. Dashboard
- Total Employees এবং Total Assets দেখানো।
- Available, Assigned, Maintenance এবং Retired Asset-এর সংখ্যা দেখা।
- Recent Asset Assignments দেখা।
- গুরুত্বপূর্ণ Management Page-এ দ্রুত যাওয়ার সুবিধা।

### 2. Employee Management
- নতুন Employee তৈরি করা।
- Employee Information Update করা।
- Employee Information Delete করা।
- Employee Search এবং Filter করা।
- Employee ID, Name, Email, Department এবং Status পরিচালনা করা।

### 3. Asset Management
- নতুন Asset তৈরি করা।
- Asset Information Update এবং Delete করা।
- Asset Category পরিচালনা করা।
- Asset Tag, Name, Brand এবং Model দিয়ে Search করা।
- Status এবং Category অনুযায়ী Filter করা।
- Asset Status পরিচালনা:
  - Available
  - Assigned
  - Maintenance
  - Retired

### 4. Assignment Management
- Employee-কে Asset Assign করা।
- Assignment Information দেখা, Update এবং Delete করা।
- Asset Return Management।
- Active এবং Returned Assignment দেখা।
- Employee ও Asset Information দিয়ে Search করা।
- Assignment Date এবং Status অনুযায়ী Filter করা।
- একই Asset একাধিক Employee-কে Active অবস্থায় Assign হওয়া প্রতিরোধ করা।
- Asset Return বা Active Assignment Delete করার পর Available Status-এ ফিরিয়ে আনা।

### 5. Authentication, User Management & Custom Permission System
- Username এবং Password ভিত্তিক Login ও Secure POST Logout।
- Login ছাড়া কোনো ITAMS Module বা Dashboard-এ প্রবেশ করা যাবে না।
- **Super Administrator** (Superuser):
  - সকল Module এবং Django Admin-এ পূর্ণ প্রবেশাধিকার।
  - Normal User তৈরি, Profile Edit, Activate/Deactivate এবং Password Reset করা।
  - প্রতিটি Normal User-এর জন্য আলাদাভাবে Module-wise Permission (View, Add, Edit, Delete) নির্ধারণ ও আপডেট করা।
- **Normal User**:
  - সর্বদা `is_superuser = False` এবং `is_staff = False` হিসেবে তৈরি হয়।
  - শুধুমাত্র অনুমোদিত Module ও Action (View, Add, Edit, Delete, Return) ব্যবহার করতে পারে।
  - Add, Edit বা Delete Permission দিলে View Permission বাধ্যতামূলকভাবে যুক্ত থাকতে হয়।
  - User Management এবং Django Admin-এ প্রবেশাধিকার সম্পূর্ণ নিষিদ্ধ (403 Forbidden)।
  - Inactive User লগইন করতে পারবে না।
  - Sidebar Navigation এবং Action Button গুলো অনুমোদিত Permission অনুযায়ী প্রদর্শিত হয়।

### 6. Reports & Export System
- **Reports Dashboard** (`/reports/`): শুধুমাত্র অনুমতিপ্রাপ্ত (Permitted) মডিউলের কার্ড এবং সংক্ষিপ্ত পরিসংখ্যান প্রদর্শন।
- **Employee Reports**: All, Active, Inactive এবং Department-wise রিপোর্ট, Search/Status/Department ফিল্টার, Pagination এবং Empty State।
- **Asset Reports**: Complete Inventory, Available, Assigned, Maintenance, Retired এবং Category-wise রিপোর্ট, Search/Filter ও Pagination।
- **Assignment Reports**: Complete History, Active, Returned, Employee-wise এবং Asset-wise রিপোর্ট, Assigned-date ও Return-date রেঞ্জ ভ্যালিডেশন।
- **Summary Reports & Charts** (`/reports/summary/`): শুধুমাত্র অনুমোদিত মডিউলগুলোর ডেটা থেকে ডাইনামিক Employee, Asset এবং Assignment Status চার্ট (Chart.js)।
- **CSV, Excel (XLSX) এবং PDF Export**:
  - সক্রিয় GET ফিল্টার অনুযায়ী স্ক্রিনে প্রদর্শিত ফলাফলই CSV, `openpyxl` (XLSX) এবং `ReportLab` (Landscape PDF) ফরম্যাটে ডাউনলোড হয়।
  - CSV/Excel এক্সপোর্টে Formula-Injection সুরক্ষা এবং PDF-এ প্রতিটি পেজে রিপিটিং হেডার ও ফিল্টার সামারি রয়েছে।
  - প্রতিটি রিপোর্ট ও এক্সপোর্ট URL-এ `reports.view_reports` এবং সংশ্লিষ্ট মডিউলের View Permission যাচাই বাধ্যতামূলক।

### 7. Maintenance Management Module
- **Maintenance List & Summary** (`/maintenance/`): Total, Reported, In Progress, Completed, Cancelled সংখ্যা ও মোট খরচ প্রদর্শন এবং Search/Status/Type/Priority/Provider/Date Range ফিল্টার ও Pagination।
- **Atomic Asset Status Integration**:
  - শুধুমাত্র `Available` এবং Active Assignment বা খোলা Maintenance Ticket বিহীন Asset-এর জন্য Maintenance Record তৈরি করা যায়।
  - Maintenance `In Progress` হলে স্বয়ংক্রিয়ভাবে Asset `Maintenance` স্ট্যাটাসে যায়, `Completed` বা `Cancelled` হলে আগের স্ট্যাটাসে (`Available`) ফিরে আসে (`Retired` Asset কখনো পরিবর্তন হয় না)।
  - খোলা Maintenance Record থাকা Asset অ্যাসাইন করা যায় না এবং প্রতিটি Asset-এর সম্পূর্ণ Maintenance History (`/maintenance/asset/<asset_id>/`) সংরক্ষিত থাকে।
- **Role-Based Permissions**: `maintenance.view_maintenancerecord`, `add_maintenancerecord`, `change_maintenancerecord` এবং `delete_maintenancerecord` backend view-তে যাচাই করা হয়।

### 8. Activity Log / Audit Trail Module
- **Read-Only Audit Trail** (`/activity-logs/`): Employee, Asset, AssetCategory, Assignment (`CREATE`, `UPDATE`, `RETURN`, `DELETE`), Maintenance, Login/Logout, User Management/Permission changes এবং Report Exports ট্র্যাকিং।
- **Before/After Change History**: Update অপারেশনগুলোতে Allowlist-ভিত্তিক পূর্ববর্তী ও নতুন মান JSON আকারে সংরক্ষিত হয় (পাসওয়ার্ড/টোকেন/সিক্রেট সর্বদা বাদ রাখা হয়)।
- **Search, Filters & Permissions**: Description, Object, User, Module, Action ও Date Range ফিল্টারসহ Pagination এবং `activity_logs.view_auditlog` ও read-only Django Admin সুরক্ষা।

### 9. Vendor / Supplier & Purchase Management Module
- **Vendors Directory** (`/vendors/`): Supplier কোম্পানি, যোগাযোগের তথ্য (`contact_person`, `email`, `phone`, `website`, `city`, `address`), Active/Inactive স্ট্যাটাস ব্যবস্থাপনা, Search/Filter এবং `ProtectedError` সুরক্ষা (ইতিহাস থাকলে Delete-এর বদলে Deactivate)।
- **Supplier Purchase History** (`/vendors/purchases/`): প্রতিটি Supplier-এর Invoice/Reference, Purchase Date, Total Amount এবং এক বা একাধিক IT Asset (`Asset.purchase`) লিংকিং ও Supplier-wise Asset তালিকা।
- **Reports & Audit Integration**: `/reports/vendors/` ও `/reports/purchases/` রিপোর্ট ও CSV/Excel/PDF এক্সপোর্ট এবং Activity Log-এ Vendor/Purchase কার্যক্রম সংরক্ষণ।

### 10. Demo Data
- একটি Custom Django Management Command দিয়ে Demo Data তৈরি করা।
- Employee, Asset Category, Asset এবং Assignment-এর Sample Data Insert করা।

---

## Technologies Used

| Technology | Usage |
|---|---|
| Python | Backend Programming |
| Django 5.2.19 | Web Framework |
| MySQL 8.0.46 | Database |
| HTML5 | Web Structure |
| CSS3 | Styling |
| Bootstrap 5 | Responsive UI |
| Bootstrap Icons | Icons |
| Chart.js | Summary Report Charts |
| OpenPyXL | Excel (XLSX) Export |
| ReportLab | PDF Export |
| JavaScript | Frontend Interaction |
| Git & GitHub | Version Control |

---

## Project Structure

```text
django_itams/
│
├── apps/
│   ├── accounts/
│   │   ├── migrations/
│   │   ├── admin.py
│   │   ├── decorators.py
│   │   ├── forms.py
│   │   ├── managers.py
│   │   ├── middleware.py
│   │   ├── models.py
│   │   ├── permissions.py
│   │   ├── tests.py
│   │   ├── urls.py
│   │   └── views.py
│   ├── employees/
│   │   └── management/
│   │       └── commands/
│   │           └── seed_demo_data.py
│   ├── assets/
│   ├── assignments/
│   ├── activity_logs/
│   │   ├── migrations/
│   │   ├── admin.py
│   │   ├── apps.py
│   │   ├── models.py
│   │   ├── permissions.py
│   │   ├── services.py
│   │   ├── signals.py
│   │   ├── tests.py
│   │   ├── urls.py
│   │   └── views.py
│   ├── maintenance/
│   │   ├── migrations/
│   │   ├── admin.py
│   │   ├── apps.py
│   │   ├── forms.py
│   │   ├── models.py
│   │   ├── services.py
│   │   ├── tests.py
│   │   ├── urls.py
│   │   └── views.py
│   ├── vendors/
│   │   ├── migrations/
│   │   ├── admin.py
│   │   ├── apps.py
│   │   ├── forms.py
│   │   ├── models.py
│   │   ├── tests.py
│   │   ├── urls.py
│   │   └── views.py
│   └── reports/
│       ├── migrations/
│       ├── apps.py
│       ├── exports.py
│       ├── services.py
│       ├── tests.py
│       ├── urls.py
│       └── views.py
│
├── config/
│
├── templates/
│   ├── 403.html
│   ├── base.html
│   ├── dashboard.html
│   ├── accounts/
│   ├── activity_logs/
│   ├── employees/
│   ├── assets/
│   ├── assignments/
│   ├── maintenance/
│   ├── vendors/
│   └── reports/
│
├── static/
├── media/
│
├── manage.py
├── Pipfile
├── Pipfile.lock
├── README.md
└── .gitignore
```

---

## Installation Guide

### Step 1: Clone Repository

```bash
git clone https://github.com/rakib2k6/Django-IT-Asset-Management-System.git
```

### Step 2: Project Directory-তে প্রবেশ করুন

```bash
cd Django-IT-Asset-Management-System
```

### Step 3: Pipenv Install করুন

```bash
pip install pipenv
```

### Step 4: Project Dependencies Install করুন

```bash
pipenv install
```

### Step 5: Virtual Environment Activate করুন

```bash
pipenv shell
```

---

## Database Configuration

এই Project-এ MySQL Database ব্যবহার করা হয়েছে।

প্রথমে MySQL Server চালু করুন এবং MySQL Workbench অথবা MySQL Command Line ব্যবহার করে Database তৈরি করুন।

```sql
CREATE DATABASE django_itams_db
CHARACTER SET utf8mb4
COLLATE utf8mb4_0900_ai_ci;
```

Project-এর root directory-তে `.env` নামে একটি ফাইল তৈরি করুন।

`.env` ফাইলে নিচের configuration যুক্ত করুন:

```env
SECRET_KEY=your-django-secret-key
DEBUG=True
ALLOWED_HOSTS=127.0.0.1,localhost

DB_NAME=django_itams_db
DB_USER=your_mysql_username
DB_PASSWORD=your_mysql_password
DB_HOST=127.0.0.1
DB_PORT=3307
```

**গুরুত্বপূর্ণ:** নিজের MySQL username এবং password ব্যবহার করবেন। `.env` ফাইল কখনো GitHub-এ Upload করবেন না।

---

## Run the Project

### Step 1: Apply Migrations

```bash
python manage.py makemigrations
python manage.py migrate
```

### Step 2: Create Superuser

```bash
python manage.py createsuperuser
```

Admin Username, Email এবং Password দিন।

### Step 3: Run Development Server

```bash
python manage.py runserver
```

Browser-এ Project খুলুন:

```text
http://127.0.0.1:8000/
```

Admin Panel:

```text
http://127.0.0.1:8000/admin/
```

---

## Demo Data Insert

Project-এর Management Command ব্যবহার করে Demo Data তৈরি করা যায়।

```bash
python manage.py seed_demo_data
```

এই Command-এর মাধ্যমে Sample Data তৈরি হবে:

| Data | Quantity |
|---|---:|
| Employees | 20 |
| Asset Categories | 5 |
| Assets | 30 |
| Assignments | 15 |
| Active Assignments | 7 |
| Returned Assignments | 8 |

এটি Testing এবং Demonstration-এর জন্য তৈরি করা হয়েছে।

---

## Main Application URLs

| Page | URL |
|---|---|
| Login | `/accounts/login/` |
| Logout | `/accounts/logout/` |
| Dashboard | `/` |
| User Management (Super Admin Only) | `/accounts/users/` |
| Employee Management | `/employees/` |
| Asset Management | `/assets/` |
| Assignment Management | `/assignments/` |
| Maintenance Management | `/maintenance/` |
| Asset Maintenance History | `/maintenance/asset/<asset_id>/` |
| Vendors & Suppliers | `/vendors/` |
| Supplier Purchase History | `/vendors/purchases/` |
| Activity Logs (Audit Trail) | `/activity-logs/` |
| Reports Dashboard | `/reports/` |
| Summary Reports & Charts | `/reports/summary/` |
| Employee Reports & Exports | `/reports/employees/` (`/export/csv\|excel\|pdf/`) |
| Asset Reports & Exports | `/reports/assets/` (`/export/csv\|excel\|pdf/`) |
| Assignment Reports & Exports | `/reports/assignments/` (`/export/csv\|excel\|pdf/`) |
| Vendor Reports & Exports | `/reports/vendors/` (`/export/csv\|excel\|pdf/`) |
| Purchase Reports & Exports | `/reports/purchases/` (`/export/csv\|excel\|pdf/`) |
| Admin Panel (Super Admin Only) | `/admin/` |

---

## Testing

Django System Check:

```bash
python manage.py check
```

Migration Check:

```bash
python manage.py makemigrations --check --dry-run
```

Run Tests:

```bash
python manage.py test
```

---

## Developer

**Project:** Django IT Asset Management System

**Developer:** Rakibul Islam

**GitHub:** [rakib2k6](https://github.com/rakib2k6)

**Repository:** [Django IT Asset Management System](https://github.com/rakib2k6/Django-IT-Asset-Management-System)

**Target Role:** Junior Python and Django Developer

---

## License

This project was developed for educational purposes and practical learning of Django Web Application Development.
