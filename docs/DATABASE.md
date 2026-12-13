# ITAMS Database Documentation | ডেটাবেজ গাইড

এই Documentation-এ Django IT Asset Management System (ITAMS)-এর Database Architecture, প্রধান Models, Relationships এবং Data Management Process ব্যাখ্যা করা হয়েছে।

# 1. Introduction | পরিচিতি

## 1.1 What is the Database?

Database হলো Application-এর Information সংরক্ষণ এবং পরিচালনার একটি ব্যবস্থা।

ITAMS-এ Database ব্যবহার করা হয়:

- Employee Information সংরক্ষণ করতে।
- Company Asset Inventory পরিচালনা করতে।
- Asset Assignment এবং Return Track করতে।
- Helpdesk Ticket সংরক্ষণ করতে।
- Maintenance History পরিচালনা করতে।
- Vendor এবং Purchase Information সংরক্ষণ করতে।
- Reports-এর জন্য প্রয়োজনীয় Data সংগ্রহ করতে।
- Activity Logs সংরক্ষণ করতে।

## 1.2 Database Technology

| Component | Technology |
|---|---|
| Database | MySQL |
| Backend | Django ORM |
| Database Driver | PyMySQL |
| Character Set | utf8mb4 |
| Collation | utf8mb4_0900_ai_ci |

Django ORM ব্যবহার করে Python Model-এর মাধ্যমে Database-এর সঙ্গে কাজ করা হয়।

# 2. Database Architecture | ডেটাবেজ আর্কিটেকচার

ITAMS-এর Database মূলত Relational Database Architecture অনুসরণ করে।

Relational Database-এ Data বিভিন্ন Table-এ সংরক্ষিত থাকে এবং Foreign Key-এর মাধ্যমে Table-গুলোর মধ্যে Relationship তৈরি হয়।

প্রধান Data Groups:

1. Authentication and Accounts
2. Employee Management
3. Asset Management
4. Assignment Management
5. Helpdesk Management
6. Maintenance Management
7. Vendor and Purchase Management
8. Activity Logs

# 3. Main Database Models | প্রধান Models

নিচে Application-এর প্রধান Model এবং তাদের উদ্দেশ্য দেওয়া হলো।

## 3.1 User Model

User Model Application-এর Authentication এবং User Account পরিচালনা করে।

প্রধান ব্যবহার:

- Login Authentication
- User Account Management
- Staff এবং Superuser Access
- Permission Assignment

Django Custom User Model ব্যবহার করা হয়েছে।

## 3.2 Employee Model

Employee Model প্রতিষ্ঠানের Employee Information সংরক্ষণ করে।

প্রধান Fields:

| Field | Purpose |
|---|---|
| employee_id | Unique Employee Identifier |
| first_name | Employee First Name |
| last_name | Employee Last Name |
| email | Employee Email |
| phone | Contact Number |
| department | Department |
| status | Active / Inactive |
| created_at | Record Creation Time |
| updated_at | Last Update Time |

Employee-এর সঙ্গে Assignment এবং Helpdesk Ticket-এর Relationship থাকতে পারে।

## 3.3 AssetCategory Model

AssetCategory Model Asset-এর Category পরিচালনা করে।

Examples:

- Laptop
- Desktop
- Printer
- Monitor
- Networking Equipment

প্রধান Fields:

- name
- description
- created_at

Category Name Unique হওয়া উচিত।

## 3.4 Asset Model

Asset Model প্রতিষ্ঠানের IT Equipment এবং Inventory Information সংরক্ষণ করে।

প্রধান Fields:

| Field | Purpose |
|---|---|
| asset_tag | Unique Asset Identifier |
| name | Asset Name |
| category | Asset Category |
| brand | Manufacturer / Brand |
| model_number | Model Information |
| serial_number | Serial Number |
| purchase_price | Purchase Cost |
| status | Asset Status |
| description | Additional Information |

Asset Status:

- Available
- Assigned
- Maintenance
- Retired

একটি Asset Category-এর অধীনে একাধিক Asset থাকতে পারে।

## 3.5 Assignment Model

Assignment Model Employee-কে Asset দেওয়ার Information সংরক্ষণ করে।

প্রধান Fields:

- employee
- asset
- assigned_date
- return_date
- notes

Assignment-এর মাধ্যমে জানা যায়:

- কোন Employee কোন Asset পেয়েছেন।
- কখন Asset Assign করা হয়েছে।
- Asset ফেরত দেওয়া হয়েছে কি না।
- Assignment-এর বর্তমান অবস্থা কী।

একটি Asset-এর Active Assignment এক সময়ে একটি রাখার Business Rule রয়েছে।

## 3.6 SupportTicket Model

SupportTicket Model IT Helpdesk-এর Service Request সংরক্ষণ করে।

প্রধান Fields:

- ticket_id
- employee
- assigned_to
- asset
- category
- priority
- title
- description
- status
- resolution_notes
- created_at
- updated_at

Ticket Status:

- Open
- Assigned
- In Progress
- Pending
- Resolved
- Closed

## 3.7 TicketComment Model

TicketComment Model Helpdesk Ticket-এর Discussion এবং Communication সংরক্ষণ করে।

প্রধান Fields:

- ticket
- author
- comment
- created_at

একটি Ticket-এর একাধিক Comment থাকতে পারে।

## 3.8 Maintenance Model

Maintenance Management-এর মাধ্যমে Asset-এর Repair এবং Maintenance Information পরিচালিত হয়।

ব্যবহারের উদ্দেশ্য:

- Maintenance Record তৈরি।
- Repair Information সংরক্ষণ।
- Maintenance Status Track।
- Asset-এর Service History পরিচালনা।

নির্দিষ্ট Field এবং Relationship সংশ্লিষ্ট Model Implementation অনুযায়ী নির্ধারিত।

## 3.9 Vendor and Purchase Models

Vendor Management Supplier Information সংরক্ষণ করে।

Purchase Management-এর মাধ্যমে Asset Purchase Information পরিচালনা করা হয়।

ব্যবহারের উদ্দেশ্য:

- Supplier Information সংরক্ষণ।
- Purchase Record পরিচালনা।
- Asset Acquisition Track।
- Purchase-related Report তৈরি।

নির্দিষ্ট Model Field এবং Relationship বর্তমান Application Model অনুযায়ী নির্ধারিত।

## 3.10 Activity Log Model

Activity Log Application-এর গুরুত্বপূর্ণ User Activity সংরক্ষণ করে।

ব্যবহারের উদ্দেশ্য:

- User Activity Track।
- গুরুত্বপূর্ণ পরিবর্তন পর্যবেক্ষণ।
- Administrative Activity Review।
- Accountability বজায় রাখা।

# 4. Database Relationships | Table Relationship

ITAMS-এ Foreign Key এবং Relational Mapping ব্যবহার করে Model-গুলোর মধ্যে সম্পর্ক তৈরি করা হয়।

প্রধান Relationship:

| Parent Model | Related Model | Relationship |
|---|---|---|
| AssetCategory | Asset | One-to-Many |
| Employee | Assignment | One-to-Many |
| Asset | Assignment | One-to-Many |
| Employee | SupportTicket | One-to-Many |
| User | SupportTicket | One-to-Many, optional assignment |
| SupportTicket | TicketComment | One-to-Many |
| User | TicketComment | One-to-Many |

**Example:**

একটি AssetCategory-এর অধীনে অনেক Asset থাকতে পারে।

একজন Employee সময়ের সঙ্গে একাধিক Asset Assignment পেতে পারেন।

একটি Helpdesk Ticket-এ একাধিক Comment থাকতে পারে।

# 5. Simplified Database Relationship Diagram

নিচের Diagram-টি প্রধান Database Relationship বোঝানোর জন্য তৈরি। এটি সম্পূর্ণ Physical Database Schema নয়।

```mermaid
erDiagram
    USER ||--o{ SUPPORT_TICKET : assigned_to
    USER ||--o{ TICKET_COMMENT : writes
    EMPLOYEE ||--o{ ASSIGNMENT : receives
    ASSET_CATEGORY ||--o{ ASSET : categorizes
    ASSET ||--o{ ASSIGNMENT : assigned_through
    EMPLOYEE ||--o{ SUPPORT_TICKET : creates
    ASSET ||--o{ SUPPORT_TICKET : related_to
    SUPPORT_TICKET ||--o{ TICKET_COMMENT : contains

    EMPLOYEE {
        string employee_id
        string first_name
        string last_name
        string email
    }

    ASSET {
        string asset_tag
        string name
        string status
    }

    ASSIGNMENT {
        date assigned_date
        date return_date
    }

    SUPPORT_TICKET {
        string ticket_id
        string priority
        string status
    }
```

# 6. Data Flow | ডেটা কীভাবে কাজ করে

## 6.1 Employee Registration

1. Administrator Employee Create Form খুলবেন।
2. Employee Information প্রদান করবেন।
3. Django Form Validation করবে।
4. Valid Data Database-এ Save হবে।
5. Employee List-এ নতুন Record দেখা যাবে।

## 6.2 Asset Registration

1. Asset Category তৈরি করুন।
2. Asset Create Form খুলুন।
3. Asset Information প্রদান করুন।
4. Category নির্বাচন করুন।
5. Asset Save করুন।
6. Database-এ Asset Record তৈরি হবে।

## 6.3 Asset Assignment

1. Employee নির্বাচন করুন।
2. Available Asset নির্বাচন করুন।
3. Assignment Date প্রদান করুন।
4. Assignment Save করুন।
5. Assignment Record তৈরি হবে।
6. Asset Status Assigned হবে।

## 6.4 Asset Return

1. Active Assignment নির্বাচন করুন।
2. Return Process শুরু করুন।
3. Return Date সংরক্ষণ করুন।
4. Assignment Returned হিসেবে গণ্য হবে।
5. Asset Status Available হবে।

## 6.5 Helpdesk Ticket

1. Employee Ticket তৈরি করবেন।
2. Ticket Database-এ Save হবে।
3. IT Staff Ticket Assign করবেন।
4. Ticket Status পরিবর্তিত হবে।
5. Comment এবং Resolution Information সংরক্ষিত হবে।
6. Ticket Closed হলে Workflow সম্পন্ন হবে।

# 7. Database Migrations | Database পরিবর্তন পরিচালনা

Django Migration ব্যবহার করে Model-এর পরিবর্তন Database Schema-তে প্রয়োগ করা হয়।

## 7.1 Create Migrations

```bash
python manage.py makemigrations
```

## 7.2 Apply Migrations

```bash
python manage.py migrate
```

## 7.3 Check Migration Status

```bash
python manage.py showmigrations
```

## 7.4 Check Model Changes

```bash
python manage.py makemigrations --check --dry-run
```

যদি কোনো Model Change Pending না থাকে, তাহলে সাধারণত নিচের Output দেখা যাবে:

```text
No changes detected
```

# 8. Database Configuration | Database Configuration

Database Connection Environment Variable-এর মাধ্যমে পরিচালিত হয়।

Example `.env`:

```env
DB_NAME=django_itams_db
DB_USER=your_database_user
DB_PASSWORD=your_database_password
DB_HOST=127.0.0.1
DB_PORT=3307
```

নিজের MySQL Configuration অনুযায়ী Value পরিবর্তন করতে হবে।

**Important:** `.env` কখনো GitHub Repository-তে Commit করবেন না।

# 9. Database Integrity | Data Integrity

Database Integrity নিশ্চিত করার জন্য কয়েকটি গুরুত্বপূর্ণ নিয়ম অনুসরণ করা হয়।

1. Employee ID Unique রাখা।
2. Asset Tag Unique রাখা।
3. Employee Email Unique রাখা।
4. Asset Category-এর সঙ্গে Asset Relationship বজায় রাখা।
5. Assignment-এর সময় Asset Availability যাচাই করা।
6. একটি Asset-এর একাধিক Active Assignment প্রতিরোধ করা।
7. Foreign Key Relationship সঠিকভাবে বজায় রাখা।
8. প্রয়োজন অনুযায়ী Database Transaction ব্যবহার করা।

# 10. Backup and Restore | Database Backup

Database Backup গুরুত্বপূর্ণ, কারণ এটি Data Loss থেকে Recovery করতে সাহায্য করে।

## 10.1 Create Backup

MySQL-এর `mysqldump` ব্যবহার করে Backup তৈরি করা যায়।

```bash
mysqldump -u your_database_user -p -P 3307 django_itams_db > itams_backup.sql
```

Password Prompt এলে Database Password প্রদান করুন।

## 10.2 Restore Backup

```bash
mysql -u your_database_user -p -P 3307 django_itams_db < itams_backup.sql
```

**Important:** Restore করার আগে Database এবং Backup File সঠিক কি না যাচাই করুন। Restore Existing Data পরিবর্তন করতে পারে।

# 11. Useful Database Commands

| Command | Purpose |
|---|---|
| `python manage.py dbshell` | Database Shell |
| `python manage.py showmigrations` | Migration Status |
| `python manage.py migrate` | Apply Migrations |
| `python manage.py makemigrations` | Create Migrations |
| `python manage.py check` | Project Configuration Check |
| `python manage.py dumpdata` | Export Django Data |
| `python manage.py loaddata` | Import Fixture Data |

# 12. Best Practices | ভালো অভ্যাস

1. Database Model পরিবর্তনের পর Migration তৈরি করুন।
2. Migration Apply করার আগে পরিবর্তন Review করুন।
3. Unique Field সঠিকভাবে ব্যবহার করুন।
4. Foreign Key Relationship বজায় রাখুন।
5. Production Database-এর নিয়মিত Backup রাখুন।
6. Sensitive Information নিরাপদ রাখুন।
7. Database Credentials `.env`-এ রাখুন।
8. Production-এ সরাসরি Database Record পরিবর্তন এড়িয়ে চলুন।
9. গুরুত্বপূর্ণ Operation-এ Transaction ব্যবহার করুন।
10. Backup Restore Process নিয়মিত Test করুন।

# 13. Conclusion | উপসংহার

ITAMS Database Architecture Application-এর Employee, Asset, Assignment, Helpdesk, Maintenance, Vendor এবং অন্যান্য Management Data সংগঠিতভাবে পরিচালনা করতে সাহায্য করে।

Django ORM, MySQL এবং Relational Database Design-এর মাধ্যমে Application-এর Data সংরক্ষণ, Retrieval এবং Management করা হয়।

**Related Documentation:**

- [README](../README.md)
- [Installation Guide](INSTALLATION.md)
- [User Guide](USER_GUIDE.md)
- [Features](FEATURES.md)
- [Permissions](PERMISSIONS.md)
- [Reports](REPORTS.md)
- [Development Guide](DEVELOPMENT.md)