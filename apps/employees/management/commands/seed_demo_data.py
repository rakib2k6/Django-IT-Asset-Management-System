
from datetime import date, timedelta
from decimal import Decimal

from django.core.management.base import BaseCommand
from django.db import transaction

from apps.employees.models import Employee
from apps.assets.models import Asset, AssetCategory
from apps.assignments.models import Assignment


class Command(BaseCommand):
    help = "Insert demo data for ITAMS testing"

    @transaction.atomic
    def handle(self, *args, **options):

        self.stdout.write("Creating ITAMS demo data...")

        # 1. Create Asset Categories
        category_names = [
            "Laptop",
            "Desktop",
            "Monitor",
            "Printer",
            "Networking",
        ]

        categories = {}

        for name in category_names:
            category, created = AssetCategory.objects.get_or_create(
                name=name,
                defaults={"description": f"Demo {name} category"},
            )
            categories[name] = category

        # 2. Create Employees
        employee_names = [
            ("Rakib", "Hasan"),
            ("Tanvir", "Ahmed"),
            ("Sakib", "Rahman"),
            ("Nusrat", "Jahan"),
            ("Fahim", "Hossain"),
            ("Mim", "Akter"),
            ("Shakib", "Islam"),
            ("Sadia", "Khan"),
            ("Rifat", "Karim"),
            ("Sumaiya", "Islam"),
            ("Mehedi", "Hasan"),
            ("Tanjim", "Rahman"),
            ("Farhan", "Ahmed"),
            ("Ayesha", "Siddika"),
            ("Imran", "Hossain"),
            ("Nabila", "Akter"),
            ("Arif", "Mahmud"),
            ("Jannat", "Ara"),
            ("Siam", "Uddin"),
            ("Tasnim", "Jahan"),
        ]

        departments = [
            "IT",
            "HR",
            "Finance",
            "Marketing",
            "Administration",
        ]

        employees = []

        for i, (first_name, last_name) in enumerate(employee_names, start=1):
            employee, created = Employee.objects.get_or_create(
                employee_id=f"DEMO-EMP-{i:03d}",
                defaults={
                    "first_name": first_name,
                    "last_name": last_name,
                    "email": f"demo.employee{i:03d}@example.com",
                    "phone": f"0170000{i:04d}",
                    "department": departments[(i - 1) % len(departments)],
                    "status": "active",
                },
            )
            employees.append(employee)

        # 3. Create Assets
        asset_names = [
            ("Dell Latitude 5450", "Dell", "Laptop"),
            ("HP EliteBook 840", "HP", "Laptop"),
            ("Lenovo ThinkPad E14", "Lenovo", "Laptop"),
            ("Dell OptiPlex 7010", "Dell", "Desktop"),
            ("HP ProDesk 400", "HP", "Desktop"),
            ("Samsung 24-inch Monitor", "Samsung", "Monitor"),
            ("LG 27-inch Monitor", "LG", "Monitor"),
            ("Canon Laser Printer", "Canon", "Printer"),
            ("HP LaserJet Pro", "HP", "Printer"),
            ("TP-Link Router", "TP-Link", "Networking"),
            ("Cisco Network Switch", "Cisco", "Networking"),
            ("Dell Latitude 3440", "Dell", "Laptop"),
            ("HP ProBook 450", "HP", "Laptop"),
            ("Lenovo ThinkCentre", "Lenovo", "Desktop"),
            ("Asus Business Monitor", "Asus", "Monitor"),
            ("Acer Aspire Laptop", "Acer", "Laptop"),
            ("Dell Vostro Desktop", "Dell", "Desktop"),
            ("Brother Printer", "Brother", "Printer"),
            ("D-Link Router", "D-Link", "Networking"),
            ("Samsung Business Monitor", "Samsung", "Monitor"),
            ("HP EliteDesk", "HP", "Desktop"),
            ("Lenovo IdeaPad", "Lenovo", "Laptop"),
            ("Canon Office Printer", "Canon", "Printer"),
            ("TP-Link Access Point", "TP-Link", "Networking"),
            ("Dell Precision Workstation", "Dell", "Desktop"),
            ("LG UltraWide Monitor", "LG", "Monitor"),
            ("HP ZBook", "HP", "Laptop"),
            ("Cisco Router", "Cisco", "Networking"),
            ("Epson Office Printer", "Epson", "Printer"),
            ("Asus ExpertBook", "Asus", "Laptop"),
        ]

        assets = []

        for i, (name, brand, category_name) in enumerate(asset_names, start=1):

            if i <= 15:
                status = "available"
            elif i <= 22:
                status = "available"
            elif i <= 25:
                status = "maintenance"
            else:
                status = "retired"

            asset, created = Asset.objects.get_or_create(
                asset_tag=f"DEMO-LAP-{i:03d}",
                defaults={
                    "name": name,
                    "category": categories[category_name],
                    "brand": brand,
                    "model_number": f"MODEL-{i:03d}",
                    "serial_number": f"DEMO-SN-{i:03d}",
                    
                    "purchase_price": Decimal("45000.00") + (i * Decimal("1000.00")),
                    "status": status,
                    "description": "This is sample asset data for ITAMS testing.",
                },
            )
            assets.append(asset)

        # 4. Create 15 Assignments
        for i in range(15):

            employee = employees[i]
            asset = assets[i]

            assigned_date = date.today() - timedelta(days=30 - i)

            # First 8 assignments are returned.
            if i < 8:
                return_date = assigned_date + timedelta(days=7)
                notes = "Demo assignment - returned"
            else:
                return_date = None
                notes = "Demo assignment - currently active"

            assignment, created = Assignment.objects.update_or_create(
                employee=employee,
                asset=asset,
                assigned_date=assigned_date,
                defaults={
                    "return_date": return_date,
                    "notes": notes,
                },
            )

            # Keep Asset status synchronized with assignment status.
            asset.status = "available" if return_date else "assigned"
            asset.save(update_fields=["status"])

        self.stdout.write(
            self.style.SUCCESS(
                "Demo data created successfully!"
            )
        )

        self.stdout.write(f"Employees: {len(employees)}")
        self.stdout.write(f"Categories: {len(categories)}")
        self.stdout.write(f"Assets: {len(assets)}")
        self.stdout.write("Assignments: 15")
        self.stdout.write("Returned assignments: 8")
        self.stdout.write("Active assignments: 7")
