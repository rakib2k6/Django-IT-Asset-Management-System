# ITAMS — IT Asset Management System

<p align="center">
  <strong>A Django-Based IT Asset and Operations Management System</strong>
</p>

<p align="center">
  <img src="https://img.shields.io/badge/Python-3.14-blue?logo=python" alt="Python">
  <img src="https://img.shields.io/badge/Django-5.2.19-green?logo=django" alt="Django">
  <img src="https://img.shields.io/badge/MySQL-8.0-orange?logo=mysql" alt="MySQL">
  <img src="https://img.shields.io/badge/Bootstrap-5-purple?logo=bootstrap" alt="Bootstrap">
  <img src="https://img.shields.io/badge/License-MIT-yellow.svg" alt="License">
</p>

---

## 1. Project Overview | প্রজেক্ট পরিচিতি

**IT Asset Management System (ITAMS)** is a web-based application developed using Django and MySQL. It helps organizations manage their IT assets, employees, assignments, maintenance activities, vendors, purchases, and IT support requests from a centralized platform.

ITAMS-এর মূল উদ্দেশ্য হলো প্রতিষ্ঠানের সকল IT Asset এবং সংশ্লিষ্ট Operations একটি Centralized System থেকে পরিচালনা করা।

এই Application ব্যবহার করে Administrator এবং Authorized Users সহজেই:

- Employee Information পরিচালনা করতে পারবেন।
- IT Asset Inventory Track করতে পারবেন।
- Employee-দের কাছে Asset Assign এবং Return পরিচালনা করতে পারবেন।
- Asset Maintenance History সংরক্ষণ করতে পারবেন।
- Vendor এবং Purchase Information পরিচালনা করতে পারবেন।
- IT Helpdesk Support Ticket পরিচালনা করতে পারবেন।
- Activity Logs পর্যবেক্ষণ করতে পারবেন।
- Reports তৈরি এবং Export করতে পারবেন।

## 2. Why Use ITAMS? | কেন ITAMS ব্যবহার করবেন?

অনেক প্রতিষ্ঠানে IT Asset Information বিভিন্ন Spreadsheet, Document অথবা Manual Register-এ সংরক্ষণ করা হয়।

এতে কিছু সমস্যা তৈরি হতে পারে:

- কোন Asset কার কাছে রয়েছে তা খুঁজে পাওয়া কঠিন।
- Asset Return History Track করা কঠিন।
- Maintenance Record আলাদাভাবে সংরক্ষণ করতে হয়।
- Purchase এবং Vendor Information ছড়িয়ে থাকে।
- IT Support Request Track করা কঠিন।
- Management Report তৈরি করতে সময় লাগে।

ITAMS এসব Information একটি Centralized Application-এ সংগঠিতভাবে পরিচালনা করতে সাহায্য করে।

## 3. Key Features | প্রধান Features

### Authentication and User Management
- Custom Django User Model.
- User Login and Logout.
- Super Administrator Access.
- Normal User Management.
- Module-based Permissions.
- Action-based Access Control.

### Employee Management
- Create Employee.
- View Employee List.
- Update Employee Information.
- Delete Employee.
- Employee Search.
- Employee Status Management.

### Asset Management
- Asset Category Management.
- Asset Registration.
- Asset Inventory List.
- Asset Update and Delete.
- Asset Search.
- Asset Status Tracking.

### Assignment Management
- Assign Asset to Employee.
- View Assignment History.
- Update Assignment.
- Return Asset.
- Track Active Assignments.
- Track Returned Assignments.
- Assignment Search and Filtering.

### Dashboard
- Centralized Dashboard.
- Employee Overview.
- Asset Status Overview.
- Assignment Overview.
- Summary Cards.
- Asset Status Progress Indicators.

### Maintenance Management
- Asset Maintenance Records.
- Maintenance History.
- Maintenance-related Asset Tracking.

### Vendor and Purchase Management
- Vendor Information Management.
- Supplier Records.
- Purchase Record Management.
- Vendor and Purchase Reports.

### IT Helpdesk
- Support Ticket Creation.
- Ticket Assignment.
- Ticket Priority Management.
- Ticket Status Management.
- Ticket Comments.
- Resolution Workflow.
- Helpdesk Reporting.

### Activity Logs
- User Activity Tracking.
- Activity History.
- Administrative Activity Monitoring.

### Reports and Export
- Employee Reports.
- Asset Reports.
- Assignment Reports.
- Vendor Reports.
- Purchase Reports.
- Helpdesk Reports.
- Summary Cards and Breakdown Tables.
- Search and Filtering.
- CSV Export.
- Excel Export.
- PDF Export.

## 4. Technology Stack | ব্যবহৃত প্রযুক্তি

| Technology | Purpose |
|---|---|
| Python 3.14.6 | Backend Programming |
| Django 5.2.19 | Web Framework |
| MySQL 8.0.46 | Database |
| PyMySQL | MySQL Database Driver |
| HTML5 | Frontend Structure |
| CSS3 | Styling |
| Bootstrap 5 | Responsive UI |
| JavaScript | Frontend Interaction |
| Django Templates | Dynamic HTML |
| Django Jazzmin | Admin Interface |
| Pipenv | Dependency Management |
| Git | Version Control |
| GitHub | Source Code Hosting |

## 5. Project Architecture | Project Structure

The project follows a modular Django application architecture.

```text
django_itams/
│
├── apps/
│   ├── accounts/
│   ├── employees/
│   ├── assets/
│   ├── assignments/
│   ├── maintenance/
│   ├── vendors/
│   ├── helpdesk/
│   ├── warranty_repairs/
│   ├── reports/
│   └── activity_logs/
│
├── config/
│   ├── settings.py
│   ├── urls.py
│   ├── views.py
│   └── ...
│
├── templates/
│   ├── base.html
│   ├── accounts/
│   ├── employees/
│   ├── assets/
│   ├── assignments/
│   ├── maintenance/
│   ├── vendors/
│   ├── helpdesk/
│   ├── warranty_repairs/
│   └── reports/
│
├── docs/
│   ├── INSTALLATION.md
│   ├── USER_GUIDE.md
│   ├── FEATURES.md
│   ├── PERMISSIONS.md
│   ├── DATABASE.md
│   ├── REPORTS.md
│   ├── DEVELOPMENT.md
│   └── CHANGELOG.md
│
├── manage.py
├── Pipfile
├── Pipfile.lock
├── README.md
└── .gitignore
```

*Note: This is a simplified project structure. Individual Django Apps contain their own Models, Views, Forms, URLs, Admin configurations and Migrations.*

## 6. Installation and Setup | Installation Guide

### 6.1 Prerequisites

Before installing ITAMS, make sure you have:

- Python 3.14.6
- MySQL 8.0
- Pipenv
- Git
- A Code Editor (VS Code recommended)

### 6.2 Clone Repository

```bash
git clone https://github.com/rakib2k6/Django-IT-Asset-Management-System.git
```

Navigate to the project directory:

```bash
cd Django-IT-Asset-Management-System
```

### 6.3 Install Pipenv

```bash
pip install pipenv
```

### 6.4 Install Project Dependencies

```bash
pipenv install
```

### 6.5 Activate Virtual Environment

```bash
pipenv shell
```

### 6.6 Create MySQL Database

Open MySQL and create the database:

```sql
CREATE DATABASE django_itams_db
CHARACTER SET utf8mb4
COLLATE utf8mb4_0900_ai_ci;
```

### 6.7 Configure Environment Variables

Create a `.env` file in the project root directory.

Example:

```env
SECRET_KEY=your_django_secret_key
DEBUG=True
ALLOWED_HOSTS=127.0.0.1,localhost

DB_NAME=django_itams_db
DB_USER=your_database_user
DB_PASSWORD=your_database_password
DB_HOST=127.0.0.1
DB_PORT=3307
```

Replace the example values with your local configuration.

**Important:** Never upload your `.env` file or real database credentials to GitHub.

### 6.8 Apply Database Migrations

```bash
python manage.py migrate
```

### 6.9 Create Super Administrator

```bash
python manage.py createsuperuser
```

Follow the prompts to create your administrator account.

### 6.10 Run Development Server

```bash
python manage.py runserver
```

Open your browser:

```text
http://127.0.0.1:8000/
```

Admin Panel:

```text
http://127.0.0.1:8000/admin/
```

## 7. Application Modules | কোন Section কী কাজ করে?

| Module | URL | Purpose |
|---|---|---|
| Dashboard | `/` | Centralized Overview |
| Accounts | `/accounts/` | Authentication and User Management |
| Employees | `/employees/` | Employee Records |
| Assets | `/assets/` | IT Asset Inventory |
| Assignments | `/assignments/` | Asset Assignment and Return |
| Maintenance | `/maintenance/` | Maintenance Management |
| Vendors | `/vendors/` | Vendor &amp; Repair Shop Management |
| Purchase History | `/vendors/purchases/` | Purchase Records |
| Helpdesk | `/helpdesk/` | Support Ticket Management |
| Warranty Management | `/warranty-repairs/warranties/` | Asset Warranty Coverage &amp; Expiry |
| Warranty Claims | `/warranty-repairs/claims/` | Warranty Claim Submission &amp; Outcomes |
| Repair Management | `/warranty-repairs/repairs/` | Internal &amp; External Repair Workflows |
| Repair History | `/warranty-repairs/history/` | Consolidated Repair &amp; Maintenance Log |
| Activity Logs | `/activity-logs/` | Activity Tracking |
| Reports | `/reports/` | Management Reports |
| Reports Summary | `/reports/summary/` | Summary Information |
| Employee Reports | `/reports/employees/` | Employee Reports |
| Asset Reports | `/reports/assets/` | Asset Reports |
| Assignment Reports | `/reports/assignments/` | Assignment Reports |
| Vendor Reports | `/reports/vendors/` | Vendor Reports |
| Purchase Reports | `/reports/purchases/` | Purchase Reports |
| Helpdesk Reports | `/reports/helpdesk/` | Ticket Reports |
| Warranty Reports | `/reports/warranties/` | Warranty Overview &amp; 30/60/90-Day Expiry |
| Warranty Claims Reports | `/reports/warranty-claims/` | Warranty Claims &amp; Outcomes |
| Repair Reports | `/reports/repairs/` | Repair Costs, Shop Performance &amp; Downtime |
| Admin | `/admin/` | Django Administration |

*Some URLs require authentication and the appropriate permissions.*

## 8. User Roles and Permissions

ITAMS supports different access levels.

### Super Administrator

- Full Administrative Access.
- User Management.
- Permission Management.
- Access to Authorized Management Modules.
- Administrative Operations.

### Normal User

Normal Users can access only the Modules and Actions permitted by the Administrator.

Permission Actions may include:

- View
- Add
- Edit
- Delete

Helpdesk Reports additionally require the appropriate Helpdesk View Permission.

## 9. Basic Application Workflow | কীভাবে ব্যবহার করবেন?

A typical ITAMS workflow:

**Step 1 — Employee Management**

Create Employee Records and maintain Employee Information.

**Step 2 — Asset Category**

Create Asset Categories such as Laptop, Desktop, Printer and Networking Equipment.

**Step 3 — Asset Registration**

Register IT Equipment with Asset Tag, Name, Brand, Model and Category.

**Step 4 — Asset Assignment**

Select an Employee and an Available Asset to create an Assignment.

**Step 5 — Asset Return**

When an Employee returns an Asset, complete the Return Workflow.

**Step 6 — Maintenance**

Record and monitor Asset Maintenance Activities.

**Step 7 — Helpdesk**

Create and manage IT Support Tickets.

**Step 8 — Vendor and Purchase**

Maintain Supplier and Purchase Records.

**Step 9 — Reports**

Review Management Reports and Export Data.

## 10. Testing and Validation

Run the following commands from the project directory.

### Django System Check

```bash
python manage.py check
```

### Migration Check

```bash
python manage.py makemigrations --check --dry-run
```

### Run Automated Tests

```bash
python manage.py test
```

### View Migration Status

```bash
python manage.py showmigrations
```

## 11. Documentation | বিস্তারিত Documentation

For detailed instructions, see the following documents:

| Documentation | Description |
|---|---|
| [Installation Guide](docs/INSTALLATION.md) | Project Setup and Installation |
| [User Guide](docs/USER_GUIDE.md) | Step-by-Step Application Usage |
| [Features](docs/FEATURES.md) | Detailed Module Features |
| [Permissions](docs/PERMISSIONS.md) | User Roles and Permissions |
| [Database](docs/DATABASE.md) | Database Architecture and Models |
| [Reports](docs/REPORTS.md) | Reporting and Export Guide |
| [Development](docs/DEVELOPMENT.md) | Developer Guide and Workflow |
| [Changelog](docs/CHANGELOG.md) | Project Update History |

## 12. Security and Configuration Notes

- Keep `.env` outside Git version control.
- Do not publish Database Passwords or Secret Keys.
- Use appropriate User Permissions.
- Review Access Control when adding new Features.
- Use `DEBUG=False` for Production Deployment.
- Configure Production Hosts and Database Credentials appropriately.

## 13. Future Improvements

Potential future enhancements:

- REST API Integration.
- Advanced Analytics.
- Email Notifications.
- Automated Helpdesk Notifications.
- Advanced Asset Lifecycle Tracking.
- Additional Automated Tests.
- Deployment Automation.
- Production Monitoring.

These are possible future enhancements, not claims about currently implemented functionality.

## 14. Developer Information

**Developer:** Rakibul Islam

**GitHub:** [rakib2k6](https://github.com/rakib2k6)

**Repository:** [Django IT Asset Management System](https://github.com/rakib2k6/Django-IT-Asset-Management-System)

**Project Type:** Portfolio / IT Management Application

**Primary Focus:** Python, Django, MySQL and Bootstrap.

## 15. License

This project is distributed under the MIT License.

If the repository does not yet contain a `LICENSE` file, add the appropriate license file before presenting the project as formally licensed under MIT.

---

<p align="center">
  <strong>ITAMS — Manage Your IT Assets Smarter.</strong>
</p>

<p align="center">
  Built with Python, Django and MySQL.
</p>