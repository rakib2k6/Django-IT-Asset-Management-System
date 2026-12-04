# Django IT Asset Management System (ITAMS)

A basic-to-mid-level IT Asset Management System built with Django and MySQL.

## Project Overview

This application helps an organization manage IT assets, employee information, asset assignments, and returns from a centralized system.

## Features

- Email-based user authentication
- Employee management (CRUD)
- IT asset management (CRUD)
- Asset category management
- Asset assignment and return
- Assignment history
- Dashboard with asset statistics

## Technology Stack

- Python
- Django
- MySQL
- HTML5
- CSS3
- Bootstrap
- JavaScript
- Git and GitHub
- Pipenv

## Project Structure

```text
django_itams/
├── config/
├── apps/
│   ├── accounts/
│   ├── employees/
│   ├── assets/
│   └── assignments/
├── templates/
├── static/
├── media/
├── docs/
├── manage.py
├── Pipfile
└── Pipfile.lock
```

## Installation

### 1. Clone the repository

```bash
git clone YOUR_REPOSITORY_URL
cd django_itams
```

### 2. Install dependencies

```bash
pipenv install
```

### 3. Configure environment variables

Create a `.env` file in the project root using `.env.example` as a reference.

Configure your local Django secret key and MySQL database credentials.

### 4. Run database migrations

```bash
pipenv run python manage.py migrate
```

### 5. Run the development server

```bash
pipenv run python manage.py runserver
```

## Project Documentation

See `docs/PROJECT_DOCUMENTATION.md` for the project scope, modules, database design, and development roadmap.

## Project Status

Currently under development.

## Author

Rakibul Islam

GitHub: [rakib2k6](https://github.com/rakib2k6)
