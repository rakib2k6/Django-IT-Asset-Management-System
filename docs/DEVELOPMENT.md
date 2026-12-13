# ITAMS Development Documentation | ডেভেলপার গাইড

এই Documentation Django IT Asset Management System (ITAMS)-এর Development, Project Architecture, Code Organization এবং Contribution Workflow ব্যাখ্যা করে।

# 1. Introduction | পরিচিতি

ITAMS একটি Django-based IT Asset Management Application।

Project-এর মূল উদ্দেশ্য হলো প্রতিষ্ঠানের Employee, IT Asset, Assignment, Maintenance, Vendor, Purchase এবং Helpdesk Operations একটি Centralized Application থেকে পরিচালনা করা।

এই Documentation Developers-দের Project বুঝতে, নতুন Feature তৈরি করতে এবং Existing Code Maintain করতে সাহায্য করবে।

# 2. Technology Stack | ব্যবহৃত প্রযুক্তি

| Technology | Purpose |
|---|---|
| Python 3.14.6 | Backend Programming |
| Django 5.2.19 | Web Framework |
| MySQL 8.0.46 | Relational Database |
| PyMySQL | MySQL Driver |
| HTML5 | Page Structure |
| CSS3 | Styling |
| Bootstrap 5 | Responsive UI |
| JavaScript | Frontend Interaction |
| Bootstrap Icons | Interface Icons |
| Django Templates | Dynamic HTML Rendering |
| Git | Version Control |
| GitHub | Source Code Hosting |
| Django Jazzmin | Admin Interface Customization |

# 3. Development Environment Setup

## 3.1 Requirements

Development শুরু করার আগে প্রয়োজন:

- Python 3.14.6
- MySQL 8.0.46
- Pipenv
- Git
- Visual Studio Code অথবা অন্য Code Editor
- Web Browser

## 3.2 Clone Repository

```bash
git clone https://github.com/rakib2k6/Django-IT-Asset-Management-System.git
```

Project Directory-তে প্রবেশ করুন:

```bash
cd Django-IT-Asset-Management-System
```

## 3.3 Install Dependencies

```bash
pip install pipenv
pipenv install
```

Virtual Environment Activate করুন:

```bash
pipenv shell
```

# 4. Project Architecture | প্রজেক্ট আর্কিটেকচার

ITAMS Django-এর Modular Application Architecture অনুসরণ করে।

প্রতিটি Major Business Feature আলাদা Django App-এ সংগঠিত।

প্রধান Apps:

| App | Responsibility |
|---|---|
| accounts | Authentication and Permissions |
| employees | Employee Management |
| assets | Asset Inventory |
| assignments | Asset Assignment |
| maintenance | Asset Maintenance |
| vendors | Vendor and Purchase Management |
| helpdesk | Support Ticket Management |
| reports | Reporting and Export |
| activity_logs | User Activity Tracking |

## 4.1 Django MVT Architecture

Django Model-View-Template (MVT) Architecture ব্যবহার করে।

**Model:** Database Structure এবং Data Management পরিচালনা করে।

**View:** Business Logic, Request Processing এবং Response তৈরি করে।

**Template:** HTML Interface এবং Dynamic Data Display করে।

Request Flow:

```text
User Browser
     |
     v
Django URL Routing
     |
     v
View Function
     |
     v
Model / Database
     |
     v
Template Rendering
     |
     v
HTTP Response
```

# 5. Important Project Directories

প্রধান Project Directories:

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
│   └── reports/
│
├── docs/
│
├── manage.py
├── Pipfile
├── Pipfile.lock
├── README.md
└── .gitignore
```

এটি একটি Simplified Structure; প্রতিটি App-এর ভিতরে Model, Form, View, URL, Admin এবং Migration Files রয়েছে।

# 6. Understanding a Django App

একটি সাধারণ Django App-এর গুরুত্বপূর্ণ Files:

| File | Responsibility |
|---|---|
| models.py | Database Models |
| views.py | Business Logic |
| forms.py | Form Validation |
| urls.py | URL Routing |
| admin.py | Django Admin Configuration |
| apps.py | App Configuration |
| tests.py | Automated Tests |
| migrations/ | Database Schema Changes |

## Development Flow

1. Requirement বুঝুন।
2. সংশ্লিষ্ট Django App নির্বাচন করুন।
3. Model পরিবর্তন প্রয়োজন কি না নির্ধারণ করুন।
4. প্রয়োজন হলে Form তৈরি বা Update করুন।
5. View-তে Business Logic লিখুন।
6. URL Configure করুন।
7. Bootstrap Template তৈরি বা Update করুন।
8. Test করুন।
9. Git Commit এবং Push করুন।

# 7. Frontend Development | UI Development

ITAMS Frontend-এ Django Template এবং Bootstrap 5 ব্যবহার করা হয়।

Shared Base Template:

```text
templates/base.html
```

নতুন Template-এ সাধারণত Base Template Extend করা উচিত।

Example:

```django
{% extends "base.html" %}

{% block title %}Employee List{% endblock %}

{% block content %}
<div class="container-fluid">
    <h1 class="h3 mb-4">Employee Management</h1>

    <!-- Page Content -->

</div>
{% endblock %}
```

Frontend Development Best Practices:

- Bootstrap 5 Classes ব্যবহার করুন।
- Responsive Layout তৈরি করুন।
- Shared Navigation এবং Sidebar বজায় রাখুন।
- Django Template URL Tags ব্যবহার করুন।
- Form Validation Error পরিষ্কারভাবে দেখান।
- Consistent UI বজায় রাখুন।

# 8. Backend Development | Backend Logic

Backend Development-এ Django Models, Forms, Views এবং URL Routing ব্যবহার করা হয়।

Example Model:

```python
from django.db import models


class Example(models.Model):
    name = models.CharField(max_length=100)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.name
```

Example View:

```python
from django.shortcuts import render

from .models import Example


def example_list(request):
    examples = Example.objects.all()

    return render(
        request,
        "example/example_list.html",
        {"examples": examples},
    )
```

Example URL:

```python
from django.urls import path

from . import views


app_name = "example"

urlpatterns = [
    path("", views.example_list, name="example_list"),
]
```

এই Examples শুধু Development Pattern বোঝানোর জন্য। Existing Project Code পরিবর্তনের আগে সংশ্লিষ্ট App-এর Naming এবং Architecture অনুসরণ করুন।

# 9. Database Development

Database Model পরিবর্তনের পর Django Migration Workflow অনুসরণ করুন।

```bash
python manage.py makemigrations
python manage.py migrate
```

Pending Model Changes পরীক্ষা করুন:

```bash
python manage.py makemigrations --check --dry-run
```

Migration Files Git Repository-তে Version Control-এর অধীনে রাখুন।

# 10. Authentication and Permissions

ITAMS-এ Authentication এবং Permission Management গুরুত্বপূর্ণ।

Developer-দের নিশ্চিত করতে হবে:

- Login ছাড়া Protected Page Access করা যাবে না।
- Super Administrator প্রয়োজনীয় Administrative Access পাবেন।
- Normal User শুধু অনুমোদিত Module ব্যবহার করবেন।
- View, Add, Edit এবং Delete Permission যথাযথভাবে যাচাই হবে।
- Helpdesk Ticket-এর Ownership এবং Management Rules বজায় থাকবে।
- Reports-এর Permission Requirements অনুসরণ করা হবে।

Permission-সংক্রান্ত পরিবর্তনের জন্য নিচের File-গুলো গুরুত্বপূর্ণ:

```text
apps/accounts/permissions.py
apps/accounts/views.py
```

প্রয়োজন অনুযায়ী সংশ্লিষ্ট App-এর View-তেও Authorization Check করতে হবে।

# 11. Adding a New Feature | নতুন Feature তৈরি

নতুন Feature তৈরির সাধারণ Workflow:

## Step 1: Requirement Analysis

Feature কী করবে এবং কোন App-এর সঙ্গে সম্পর্কিত তা নির্ধারণ করুন।

## Step 2: Model Development

Database-এ নতুন Data Structure প্রয়োজন হলে Model তৈরি করুন।

## Step 3: Form Development

User Input এবং Validation-এর জন্য Form তৈরি করুন।

## Step 4: View Development

Create, Read, Update এবং Delete Logic তৈরি করুন।

## Step 5: URL Configuration

নতুন Feature-এর URL Configure করুন।

## Step 6: Template Development

Bootstrap 5 ব্যবহার করে Responsive Template তৈরি করুন।

## Step 7: Permissions

সংশ্লিষ্ট User Permission যাচাই করুন।

## Step 8: Testing

Feature-এর Normal এবং Error Workflow Test করুন।

## Step 9: Git Commit

পরিবর্তিত নির্দিষ্ট Files Git-এ Commit করুন।

# 12. Running the Project

Virtual Environment Active থাকলে:

```bash
python manage.py runserver
```

Environment Active না থাকলে:

```bash
pipenv run python manage.py runserver
```

Browser:

```text
http://127.0.0.1:8000/
```

# 13. Testing and Validation

Development-এর সময় নিচের Commands ব্যবহার করুন।

## Django System Check

```bash
python manage.py check
```

## Migration Check

```bash
python manage.py makemigrations --check --dry-run
```

## Run Tests

```bash
python manage.py test
```

## Check Migration Status

```bash
python manage.py showmigrations
```

Expected Result: Project Configuration এবং Migration Checks-এ কোনো অপ্রত্যাশিত Error থাকা উচিত নয়।

# 14. Git and GitHub Workflow

Git ব্যবহার করে Source Code Version Control করা হয়।

## Check Git Status

```bash
git status
```

## Review Changes

```bash
git diff
```

## Stage Specific Files

```bash
git add apps/employees/views.py
```

উপরের Command শুধু Example। বাস্তবে যে Files পরিবর্তন করেছেন, শুধু সেগুলো Stage করুন।

## Commit Changes

```bash
git commit -m "Describe your changes"
```

## Push to GitHub

```bash
git push origin main
```

**Important:**

- `.env` Commit করবেন না।
- অপ্রয়োজনীয় Files Stage করবেন না।
- Commit Message সংক্ষিপ্ত এবং অর্থবহ রাখুন।
- Push করার আগে `git status` যাচাই করুন।

# 15. Coding Best Practices

1. প্রতিটি Django App-এর নির্দিষ্ট Responsibility বজায় রাখুন।
2. Reusable Code তৈরি করুন।
3. Meaningful Variable এবং Function Names ব্যবহার করুন।
4. Form Validation যথাযথভাবে করুন।
5. Permission Checks বাদ দেবেন না।
6. Database Relationship সঠিক রাখুন।
7. Duplicate Business Logic এড়িয়ে চলুন।
8. Bootstrap 5 UI Consistent রাখুন।
9. Error Handling পরিষ্কার রাখুন।
10. প্রয়োজন অনুযায়ী Automated Tests লিখুন।

# 16. Troubleshooting

## ModuleNotFoundError

সম্ভাব্য কারণ: Required Package Install করা নেই।

সমাধান:

```bash
pipenv install
```

## Database Connection Error

সম্ভাব্য কারণ:

- MySQL Server বন্ধ।
- Database Configuration ভুল।
- `.env`-এর Credentials ভুল।

সমাধান: MySQL Service এবং Database Configuration যাচাই করুন।

## TemplateDoesNotExist

সম্ভাব্য কারণ:

- Template File নেই।
- Template Path ভুল।
- Template Name ভুল।

সমাধান: সংশ্লিষ্ট Template Directory এবং `render()`-এর Template Path যাচাই করুন।

## NoReverseMatch

সম্ভাব্য কারণ: URL Name বা Namespace ভুল।

সমাধান: সংশ্লিষ্ট App-এর `urls.py` এবং Template URL Tag যাচাই করুন।

# 17. Future Development

Project-এর ভবিষ্যৎ উন্নয়নের জন্য সম্ভাব্য বিষয়:

- REST API Integration
- Advanced Dashboard Analytics
- Automated Email Notifications
- Advanced Search
- More Automated Tests
- Improved Reporting
- Additional Asset Lifecycle Features

এগুলো Future Enhancement-এর ধারণা; বর্তমান Implemented Feature হিসেবে বিবেচনা করা যাবে না।

# 18. Conclusion

ITAMS Modular Django Architecture ব্যবহার করে তৈরি করা হয়েছে, যাতে Application সহজে Maintain, Extend এবং Improve করা যায়।

এই Development Guide নতুন এবং Existing Developers-দের Project Structure বোঝা এবং Development Workflow অনুসরণ করতে সাহায্য করবে।

**Related Documentation:**

- [README](../README.md)
- [Installation Guide](INSTALLATION.md)
- [User Guide](USER_GUIDE.md)
- [Features](FEATURES.md)
- [Permissions](PERMISSIONS.md)
- [Database](DATABASE.md)
- [Reports](REPORTS.md)
