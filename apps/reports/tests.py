from datetime import date
import csv
import io

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.test import TestCase
from django.urls import reverse
from openpyxl import load_workbook

from apps.assets.models import Asset, AssetCategory
from apps.assignments.models import Assignment
from apps.employees.models import Employee

User = get_user_model()


class ReportsFoundationPhaseTests(TestCase):
    def setUp(self):
        self.superadmin = User.objects.create_superuser(
            username="superadmin_rep",
            email="superadmin_rep@example.com",
            first_name="Super",
            last_name="Admin",
            password="Pass123!",
        )
        self.normal_user = User.objects.create_user(
            username="normal_rep",
            email="normal_rep@example.com",
            first_name="Normal",
            last_name="User",
            password="Pass123!",
        )

    def test_unauthenticated_redirected_from_reports(self):
        url = reverse("reports:dashboard")
        response = self.client.get(url)
        self.assertRedirects(response, f"{reverse('accounts:login')}?next={url}")

    def test_superadmin_can_access_reports_and_sees_sidebar_link(self):
        self.client.force_login(self.superadmin)
        response = self.client.get(reverse("reports:dashboard"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, reverse("reports:dashboard"))

    def test_normal_user_blocked_without_reports_permission(self):
        self.client.force_login(self.normal_user)
        response = self.client.get(reverse("reports:dashboard"))
        self.assertEqual(response.status_code, 403)

    def test_normal_user_with_reports_permission_can_enter_reports_and_assign_via_form(self):
        self.client.force_login(self.superadmin)
        assign_resp = self.client.post(
            reverse("accounts:user_permissions", args=[self.normal_user.pk]),
            {"permissions": ["reports.view_reports"]},
        )
        self.assertRedirects(assign_resp, reverse("accounts:user_list"))

        self.client.force_login(self.normal_user)
        response = self.client.get(reverse("reports:dashboard"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, reverse("reports:dashboard"))


class ReportsDashboardPhaseTests(TestCase):
    def setUp(self):
        self.superadmin = User.objects.create_superuser(
            username="super_dash",
            email="super_dash@example.com",
            first_name="Super",
            last_name="Dash",
            password="Pass123!",
        )
        self.emp_only_user = User.objects.create_user(
            username="emp_rep_user",
            email="emp_rep@example.com",
            first_name="Emp",
            last_name="Rep",
            password="Pass123!",
        )
        self.reports_only_user = User.objects.create_user(
            username="rep_only",
            email="rep_only@example.com",
            first_name="Rep",
            last_name="Only",
            password="Pass123!",
        )

        cat = AssetCategory.objects.create(name="Laptop")
        emp = Employee.objects.create(
            employee_id="EMP-01",
            first_name="Rahim",
            last_name="Khan",
            email="rahim@example.com",
            department="IT",
        )
        asset = Asset.objects.create(asset_tag="LAP-01", name="MacBook", category=cat)
        Assignment.objects.create(employee=emp, asset=asset, assigned_date=date.today())

        view_reports = Permission.objects.get(
            content_type__app_label="reports", codename="view_reports"
        )
        view_employee = Permission.objects.get(
            content_type__app_label="employees", codename="view_employee"
        )
        self.reports_only_user.user_permissions.set([view_reports])
        self.emp_only_user.user_permissions.set([view_reports, view_employee])

    def test_dashboard_shows_only_permitted_module_cards(self):
        self.client.force_login(self.emp_only_user)
        resp = self.client.get(reverse("reports:dashboard"))
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, "Employee Reports")
        self.assertNotContains(resp, "Asset Reports")
        self.assertNotContains(resp, "Assignment Reports")
        self.assertIsNotNone(resp.context["employee_stats"])
        self.assertIsNone(resp.context["asset_stats"])
        self.assertIsNone(resp.context["assignment_stats"])

    def test_dashboard_without_module_permissions_omits_all_module_counts(self):
        self.client.force_login(self.reports_only_user)
        resp = self.client.get(reverse("reports:dashboard"))
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, "Limited Report Access")
        self.assertIsNone(resp.context["employee_stats"])
        self.assertIsNone(resp.context["asset_stats"])
        self.assertIsNone(resp.context["assignment_stats"])


class EmployeeReportsPhaseTests(TestCase):
    def setUp(self):
        self.superadmin = User.objects.create_superuser(
            username="super_emp_rep",
            email="super_emp_rep@example.com",
            first_name="Super",
            last_name="Admin",
            password="Pass123!",
        )
        self.reports_only = User.objects.create_user(
            username="rep_only_emp",
            email="rep_only_emp@example.com",
            first_name="Rep",
            last_name="Only",
            password="Pass123!",
        )
        self.emp_report_user = User.objects.create_user(
            username="emp_rep_allowed",
            email="emp_rep_allowed@example.com",
            first_name="Emp",
            last_name="Allowed",
            password="Pass123!",
        )

        view_reports = Permission.objects.get(
            content_type__app_label="reports", codename="view_reports"
        )
        view_employee = Permission.objects.get(
            content_type__app_label="employees", codename="view_employee"
        )
        self.reports_only.user_permissions.set([view_reports])
        self.emp_report_user.user_permissions.set([view_reports, view_employee])

        for i in range(1, 18):
            Employee.objects.create(
                employee_id=f"EMP-{i:03d}",
                first_name=f"First{i}",
                last_name=f"Last{i}",
                email=f"emp{i}@example.com",
                phone=f"0170000{i:04d}",
                department="IT" if i <= 10 else "HR",
                status="active" if i % 2 == 1 else "inactive",
            )

    def test_employee_report_requires_reports_and_employee_view_permissions(self):
        self.client.force_login(self.reports_only)
        self.assertEqual(self.client.get(reverse("reports:employee_report")).status_code, 403)

        self.client.force_login(self.emp_report_user)
        self.assertEqual(self.client.get(reverse("reports:employee_report")).status_code, 200)

    def test_employee_report_filters_search_and_pagination(self):
        self.client.force_login(self.emp_report_user)

        # Active only (9 active out of 17)
        active_resp = self.client.get(
            reverse("reports:employee_report"), {"report_type": "active"}
        )
        self.assertEqual(active_resp.status_code, 200)
        self.assertEqual(active_resp.context["summary"]["total"], 9)

        # Department filter + search
        hr_resp = self.client.get(
            reverse("reports:employee_report"),
            {"department": "HR", "status": "inactive"},
        )
        self.assertEqual(hr_resp.context["summary"]["total"], 3)

        # Pagination (17 total, 15 per page -> page 2 has 2)
        page2_resp = self.client.get(reverse("reports:employee_report"), {"page": 2})
        self.assertEqual(page2_resp.status_code, 200)
        self.assertEqual(len(page2_resp.context["employees"]), 2)

        # Invalid status shows validation warning cleanly without 500
        invalid_resp = self.client.get(
            reverse("reports:employee_report"), {"status": "bogus"}
        )
        self.assertEqual(invalid_resp.status_code, 200)
        self.assertTrue(invalid_resp.context["validation_errors"])

        # Empty state
        empty_resp = self.client.get(
            reverse("reports:employee_report"), {"q": "no_such_person"}
        )
        self.assertContains(empty_resp, "No Matching Employees Found")


class AssetReportsPhaseTests(TestCase):
    def setUp(self):
        self.reports_only = User.objects.create_user(
            username="rep_only_asset",
            email="rep_only_asset@example.com",
            first_name="Rep",
            last_name="Asset",
            password="Pass123!",
        )
        self.asset_user = User.objects.create_user(
            username="asset_rep_user",
            email="asset_rep_user@example.com",
            first_name="Asset",
            last_name="Viewer",
            password="Pass123!",
        )
        view_reports = Permission.objects.get(
            content_type__app_label="reports", codename="view_reports"
        )
        view_asset = Permission.objects.get(
            content_type__app_label="assets", codename="view_asset"
        )
        self.reports_only.user_permissions.set([view_reports])
        self.asset_user.user_permissions.set([view_reports, view_asset])

        self.cat_laptop = AssetCategory.objects.create(name="Laptop")
        self.cat_monitor = AssetCategory.objects.create(name="Monitor")

        Asset.objects.create(
            asset_tag="LAP-01",
            name="ThinkPad",
            category=self.cat_laptop,
            brand="Lenovo",
            status="available",
        )
        Asset.objects.create(
            asset_tag="LAP-02",
            name="EliteBook",
            category=self.cat_laptop,
            brand="HP",
            status="assigned",
        )
        Asset.objects.create(
            asset_tag="MON-01",
            name="UltraSharp",
            category=self.cat_monitor,
            brand="Dell",
            status="maintenance",
        )
        Asset.objects.create(
            asset_tag="MON-02",
            name="OldMonitor",
            category=self.cat_monitor,
            brand="LG",
            status="retired",
        )

    def test_asset_report_requires_reports_and_asset_view_permissions(self):
        self.client.force_login(self.reports_only)
        self.assertEqual(self.client.get(reverse("reports:asset_report")).status_code, 403)

        self.client.force_login(self.asset_user)
        self.assertEqual(self.client.get(reverse("reports:asset_report")).status_code, 200)

    def test_asset_report_status_category_search_and_validation(self):
        self.client.force_login(self.asset_user)

        for status_val in ("available", "assigned", "maintenance", "retired"):
            resp = self.client.get(
                reverse("reports:asset_report"), {"report_type": status_val}
            )
            self.assertEqual(resp.context["summary"]["total"], 1)

        cat_resp = self.client.get(
            reverse("reports:asset_report"),
            {"report_type": "category", "category": self.cat_laptop.pk},
        )
        self.assertEqual(cat_resp.context["summary"]["total"], 2)

        search_resp = self.client.get(
            reverse("reports:asset_report"), {"q": "UltraSharp"}
        )
        self.assertEqual(search_resp.context["summary"]["total"], 1)

        invalid_cat_resp = self.client.get(
            reverse("reports:asset_report"), {"category": "not_an_int"}
        )
        self.assertEqual(invalid_cat_resp.status_code, 200)
        self.assertTrue(invalid_cat_resp.context["validation_errors"])


class AssignmentReportsPhaseTests(TestCase):
    def setUp(self):
        self.reports_only = User.objects.create_user(
            username="rep_only_assign",
            email="rep_only_assign@example.com",
            first_name="Rep",
            last_name="Assign",
            password="Pass123!",
        )
        self.assign_user = User.objects.create_user(
            username="assign_rep_user",
            email="assign_rep_user@example.com",
            first_name="Assign",
            last_name="Viewer",
            password="Pass123!",
        )
        view_reports = Permission.objects.get(
            content_type__app_label="reports", codename="view_reports"
        )
        view_assign = Permission.objects.get(
            content_type__app_label="assignments", codename="view_assignment"
        )
        self.reports_only.user_permissions.set([view_reports])
        self.assign_user.user_permissions.set([view_reports, view_assign])

        cat = AssetCategory.objects.create(name="Laptop")
        self.emp1 = Employee.objects.create(
            employee_id="EMP-A1",
            first_name="Nabil",
            last_name="Hasan",
            email="nabil@example.com",
            department="IT",
        )
        self.emp2 = Employee.objects.create(
            employee_id="EMP-A2",
            first_name="Rafi",
            last_name="Islam",
            email="rafi@example.com",
            department="HR",
        )
        self.asset1 = Asset.objects.create(
            asset_tag="LAP-A1", name="Latitude", category=cat, status="assigned"
        )
        self.asset2 = Asset.objects.create(
            asset_tag="LAP-A2", name="ThinkPad", category=cat, status="available"
        )

        Assignment.objects.create(
            employee=self.emp1,
            asset=self.asset1,
            assigned_date=date(2026, 12, 1),
            return_date=None,
            notes="Active unit",
        )
        Assignment.objects.create(
            employee=self.emp2,
            asset=self.asset2,
            assigned_date=date(2026, 11, 10),
            return_date=date(2026, 11, 20),
            notes="Returned unit",
        )

    def test_assignment_report_requires_reports_and_assignment_view_permissions(self):
        self.client.force_login(self.reports_only)
        self.assertEqual(
            self.client.get(reverse("reports:assignment_report")).status_code, 403
        )

        self.client.force_login(self.assign_user)
        self.assertEqual(
            self.client.get(reverse("reports:assignment_report")).status_code, 200
        )

    def test_assignment_report_filters_date_ranges_and_validation(self):
        self.client.force_login(self.assign_user)

        active_resp = self.client.get(
            reverse("reports:assignment_report"), {"report_type": "active"}
        )
        self.assertEqual(active_resp.context["summary"]["total"], 1)

        returned_resp = self.client.get(
            reverse("reports:assignment_report"), {"report_type": "returned"}
        )
        self.assertEqual(returned_resp.context["summary"]["total"], 1)

        emp_resp = self.client.get(
            reverse("reports:assignment_report"),
            {"report_type": "employee", "employee": self.emp1.pk},
        )
        self.assertEqual(emp_resp.context["summary"]["total"], 1)

        asset_resp = self.client.get(
            reverse("reports:assignment_report"),
            {"report_type": "asset", "asset": self.asset2.pk},
        )
        self.assertEqual(asset_resp.context["summary"]["total"], 1)

        date_resp = self.client.get(
            reverse("reports:assignment_report"),
            {"assigned_from": "2026-12-01", "assigned_to": "2026-12-11"},
        )
        self.assertEqual(date_resp.context["summary"]["total"], 1)

        # Reversed range triggers validation error and returns empty queryset
        bad_range_resp = self.client.get(
            reverse("reports:assignment_report"),
            {"assigned_from": "2026-12-10", "assigned_to": "2026-12-01"},
        )
        self.assertEqual(bad_range_resp.status_code, 200)
        self.assertTrue(bad_range_resp.context["validation_errors"])
        self.assertEqual(bad_range_resp.context["summary"]["total"], 0)


class SummaryReportsChartsPhaseTests(TestCase):
    def setUp(self):
        self.superadmin = User.objects.create_superuser(
            username="super_sum",
            email="super_sum@example.com",
            first_name="Super",
            last_name="Sum",
            password="Pass123!",
        )
        self.asset_only_rep = User.objects.create_user(
            username="asset_only_rep",
            email="asset_only_rep@example.com",
            first_name="Asset",
            last_name="Rep",
            password="Pass123!",
        )
        view_reports = Permission.objects.get(
            content_type__app_label="reports", codename="view_reports"
        )
        view_asset = Permission.objects.get(
            content_type__app_label="assets", codename="view_asset"
        )
        self.asset_only_rep.user_permissions.set([view_reports, view_asset])

        cat = AssetCategory.objects.create(name="Monitor")
        emp = Employee.objects.create(
            employee_id="EMP-S1",
            first_name="Secret",
            last_name="Emp",
            email="secret_emp@example.com",
            department="SecretDept",
            status="active",
        )
        asset = Asset.objects.create(
            asset_tag="MON-S1", name="Dell 27", category=cat, status="assigned"
        )
        Assignment.objects.create(employee=emp, asset=asset, assigned_date=date.today())

    def test_superadmin_summary_includes_all_dynamic_chart_data(self):
        self.client.force_login(self.superadmin)
        resp = self.client.get(reverse("reports:summary"))
        self.assertEqual(resp.status_code, 200)
        chart_data = resp.context["chart_data"]
        self.assertEqual(chart_data["employees"]["values"], [1, 0])
        self.assertEqual(chart_data["assets"]["values"], [0, 1, 0, 0])
        self.assertEqual(chart_data["assignments"]["values"], [1, 0])

    def test_summary_omits_unauthorized_module_chart_and_table_data(self):
        self.client.force_login(self.asset_only_rep)
        resp = self.client.get(reverse("reports:summary"))
        self.assertEqual(resp.status_code, 200)
        chart_data = resp.context["chart_data"]
        self.assertIn("assets", chart_data)
        self.assertNotIn("employees", chart_data)
        self.assertNotIn("assignments", chart_data)
        self.assertNotContains(resp, "SecretDept")
        self.assertNotContains(resp, "Assignment Summary")


class ReportsExportAndIntegrationPhaseTests(TestCase):
    def setUp(self):
        self.superadmin = User.objects.create_superuser(
            username="super_exp",
            email="super_exp@example.com",
            first_name="Super",
            last_name="Exporter",
            password="Pass123!",
        )
        self.reports_only = User.objects.create_user(
            username="rep_only_exp",
            email="rep_only_exp@example.com",
            first_name="Rep",
            last_name="Only",
            password="Pass123!",
        )
        self.emp_viewer_no_reports = User.objects.create_user(
            username="emp_no_rep",
            email="emp_no_rep@example.com",
            first_name="Emp",
            last_name="NoRep",
            password="Pass123!",
        )
        self.emp_exporter = User.objects.create_user(
            username="emp_exp",
            email="emp_exp@example.com",
            first_name="Emp",
            last_name="Exporter",
            password="Pass123!",
        )

        view_reports = Permission.objects.get(
            content_type__app_label="reports", codename="view_reports"
        )
        view_employee = Permission.objects.get(
            content_type__app_label="employees", codename="view_employee"
        )
        self.reports_only.user_permissions.set([view_reports])
        self.emp_viewer_no_reports.user_permissions.set([view_employee])
        self.emp_exporter.user_permissions.set([view_reports, view_employee])

        self.cat = AssetCategory.objects.create(name="Laptop")
        self.emp1 = Employee.objects.create(
            employee_id="EMP-E1",
            first_name="=CMD()",
            last_name="ActiveUser",
            email="e1@example.com",
            phone="+8801700000001",
            department="IT",
            status="active",
        )
        self.emp2 = Employee.objects.create(
            employee_id="EMP-E2",
            first_name="@evil",
            last_name="InactiveUser",
            email="e2@example.com",
            phone="-1234",
            department="HR",
            status="inactive",
        )
        self.asset1 = Asset.objects.create(
            asset_tag="LAP-E1",
            name="ThinkPad X1",
            category=self.cat,
            brand="Lenovo",
            purchase_price="1250.50",
            status="assigned",
        )
        self.assignment1 = Assignment.objects.create(
            employee=self.emp1,
            asset=self.asset1,
            assigned_date=date(2026, 12, 1),
            notes="=1+1 & test <tag>",
        )

    def test_export_permissions_enforced_across_all_endpoints(self):
        all_export_urls = [
            reverse("reports:employee_export_csv"),
            reverse("reports:employee_export_excel"),
            reverse("reports:employee_export_pdf"),
            reverse("reports:asset_export_csv"),
            reverse("reports:asset_export_excel"),
            reverse("reports:asset_export_pdf"),
            reverse("reports:assignment_export_csv"),
            reverse("reports:assignment_export_excel"),
            reverse("reports:assignment_export_pdf"),
        ]

        # Unauthenticated redirected to login
        for url in all_export_urls:
            self.assertRedirects(
                self.client.get(url),
                f"{reverse('accounts:login')}?next={url}",
            )

        # Missing reports.view_reports -> 403 even with employees.view_employee
        self.client.force_login(self.emp_viewer_no_reports)
        for url in all_export_urls:
            self.assertEqual(self.client.get(url).status_code, 403)

        # Has reports.view_reports only -> 403 on all module exports
        self.client.force_login(self.reports_only)
        for url in all_export_urls:
            self.assertEqual(self.client.get(url).status_code, 403)

        # Has reports.view_reports + employees.view_employee -> Employee exports 200, others 403
        self.client.force_login(self.emp_exporter)
        for url in all_export_urls[:3]:
            self.assertEqual(self.client.get(url).status_code, 200)
        for url in all_export_urls[3:]:
            self.assertEqual(self.client.get(url).status_code, 403)

    def test_csv_export_respects_filters_empty_and_formula_injection(self):
        self.client.force_login(self.superadmin)
        resp = self.client.get(
            reverse("reports:employee_export_csv"), {"status": "active"}
        )
        self.assertEqual(resp.status_code, 200)
        self.assertIn("text/csv", resp["Content-Type"])

        decoded = resp.content.decode("utf-8-sig")
        rows = list(csv.reader(io.StringIO(decoded)))
        self.assertEqual(len(rows), 2)  # header + 1 active row
        self.assertEqual(rows[0][0], "Employee ID")
        self.assertEqual(rows[1][0], "EMP-E1")
        self.assertEqual(rows[1][1], "'=CMD()")
        self.assertEqual(rows[1][4], "'+8801700000001")

        # Empty CSV result still returns valid header
        empty_resp = self.client.get(
            reverse("reports:employee_export_csv"), {"q": "nonexistent_xyz"}
        )
        empty_rows = list(csv.reader(io.StringIO(empty_resp.content.decode("utf-8-sig"))))
        self.assertEqual(len(empty_rows), 1)

    def test_excel_export_valid_workbook_formatting_and_filters(self):
        self.client.force_login(self.superadmin)
        resp = self.client.get(
            reverse("reports:asset_export_excel"), {"status": "assigned"}
        )
        self.assertEqual(resp.status_code, 200)
        self.assertIn("spreadsheetml.sheet", resp["Content-Type"])

        wb = load_workbook(io.BytesIO(resp.content))
        ws = wb.active
        self.assertEqual(ws.title, "Asset Report")
        self.assertEqual(ws.cell(row=4, column=1).value, "Asset Tag")
        self.assertTrue(ws.cell(row=4, column=1).font.bold)
        self.assertEqual(ws.cell(row=5, column=1).value, "LAP-E1")
        self.assertEqual(ws.cell(row=5, column=7).value, 1250.5)
        self.assertEqual(ws.max_row, 5)

        # Assignment Excel formula sanitization & empty handling
        assign_resp = self.client.get(
            reverse("reports:assignment_export_excel"), {"status": "returned"}
        )
        assign_wb = load_workbook(io.BytesIO(assign_resp.content))
        assign_ws = assign_wb.active
        self.assertEqual(assign_ws.cell(row=5, column=1).value, "No matching records found.")

    def test_pdf_export_multipage_volume_and_special_chars(self):
        self.client.force_login(self.superadmin)
        # Create 55 additional employees to test multi-page ReportLab pagination
        Employee.objects.bulk_create([
            Employee(
                employee_id=f"BULK-{i:03d}",
                first_name=f"Emp & <{i}>",
                last_name="Tester",
                email=f"bulk{i}@example.com",
                department="Operations",
                status="active",
            )
            for i in range(1, 56)
        ])

        for url in (
            reverse("reports:employee_export_pdf"),
            reverse("reports:asset_export_pdf"),
            reverse("reports:assignment_export_pdf"),
        ):
            resp = self.client.get(url)
            self.assertEqual(resp.status_code, 200)
            self.assertEqual(resp["Content-Type"], "application/pdf")
            self.assertTrue(resp.content.startswith(b"%PDF-"))

        # Empty PDF export
        empty_pdf = self.client.get(
            reverse("reports:assignment_export_pdf"), {"status": "returned"}
        )
        self.assertEqual(empty_pdf.status_code, 200)
        self.assertTrue(empty_pdf.content.startswith(b"%PDF-"))

    def test_filter_querystring_preserved_in_report_export_links(self):
        from django.utils.html import escape

        self.client.force_login(self.superadmin)
        resp = self.client.get(
            reverse("reports:employee_report"),
            {"department": "IT", "status": "active"},
        )
        qs = escape(resp.context["filter_querystring"])
        self.assertContains(
            resp,
            f"{reverse('reports:employee_export_csv')}?{qs}",
        )
        self.assertContains(
            resp,
            f"{reverse('reports:employee_export_excel')}?{qs}",
        )
        self.assertContains(
            resp,
            f"{reverse('reports:employee_export_pdf')}?{qs}",
        )

    def test_asset_export_includes_supplier_and_invoice_columns(self):
        from apps.vendors.models import Purchase, Vendor

        vendor = Vendor.objects.create(
            name="Acme Hardware",
            vendor_code="ACME-1",
            vendor_type=Vendor.TYPE_SUPPLIER,
            is_active=True,
        )
        purchase = Purchase.objects.create(
            vendor=vendor,
            invoice_number="INV-ACME-42",
            purchase_date=date(2026, 12, 5),
        )
        self.asset1.purchase = purchase
        self.asset1.save(update_fields=["purchase"])

        self.client.force_login(self.superadmin)
        resp = self.client.get(reverse("reports:asset_export_csv"))
        self.assertEqual(resp.status_code, 200)
        rows = list(csv.reader(io.StringIO(resp.content.decode("utf-8-sig"))))
        self.assertEqual(rows[0][8], "Supplier")
        self.assertEqual(rows[0][9], "Invoice Number")
        self.assertEqual(rows[1][8], "Acme Hardware")
        self.assertEqual(rows[1][9], "INV-ACME-42")

    def test_helpdesk_report_exports_and_extended_summary_permissions(self):
        from apps.helpdesk.models import SupportTicket

        t1 = SupportTicket.objects.create(
            employee=self.emp1,
            created_by=self.superadmin,
            assigned_to=self.superadmin,
            category="hardware",
            priority="high",
            title="Screen flicker",
            description="Flickering display.",
        )

        # Missing helpdesk.view_supportticket -> 403 on helpdesk exports
        self.client.force_login(self.emp_exporter)
        for name in (
            "reports:helpdesk_export_csv",
            "reports:helpdesk_export_excel",
            "reports:helpdesk_export_pdf",
        ):
            self.assertEqual(self.client.get(reverse(name)).status_code, 403)

        # User with reports.view_reports + helpdesk.view_supportticket only
        hd_user = User.objects.create_user(
            username="hd_rep_user",
            email="hd_rep@example.com",
            password="Pass123!",
        )
        view_reports = Permission.objects.get(
            content_type__app_label="reports", codename="view_reports"
        )
        view_hd = Permission.objects.get(
            content_type__app_label="helpdesk", codename="view_supportticket"
        )
        hd_user.user_permissions.set([view_reports, view_hd])

        self.client.force_login(hd_user)
        dash = self.client.get(reverse("reports:dashboard"))
        self.assertEqual(dash.status_code, 200)
        self.assertTrue(dash.context["has_any_module_access"])
        self.assertNotContains(dash, "Limited Report Access")
        self.assertNotContains(dash, "ThinkPad X1")

        rep = self.client.get(reverse("reports:helpdesk_report"))
        self.assertEqual(rep.status_code, 200)
        self.assertContains(rep, reverse("reports:helpdesk_export_csv"))
        self.assertContains(rep, reverse("reports:helpdesk_export_excel"))
        self.assertContains(rep, reverse("reports:helpdesk_export_pdf"))

        csv_resp = self.client.get(reverse("reports:helpdesk_export_csv"), {"priority": "high"})
        self.assertEqual(csv_resp.status_code, 200)
        csv_rows = list(csv.reader(io.StringIO(csv_resp.content.decode("utf-8-sig"))))
        self.assertEqual(csv_rows[1][0], t1.ticket_id)
        self.assertEqual(csv_rows[1][6], "Super Exporter")

        xlsx_resp = self.client.get(reverse("reports:helpdesk_export_excel"))
        self.assertEqual(xlsx_resp.status_code, 200)
        self.assertEqual(load_workbook(io.BytesIO(xlsx_resp.content)).active.title, "Helpdesk Report")

        pdf_resp = self.client.get(reverse("reports:helpdesk_export_pdf"))
        self.assertEqual(pdf_resp.status_code, 200)
        self.assertTrue(pdf_resp.content.startswith(b"%PDF-"))

    def test_assignment_report_overdue_filter_and_custody_exports(self):
        from datetime import timedelta
        from django.utils import timezone

        overdue_asset = Asset.objects.create(
            asset_tag="LAP-OVER-9",
            name="Latitude Overdue",
            category=self.cat,
            status="assigned",
        )
        overdue_assign = Assignment.objects.create(
            employee=self.emp1,
            asset=overdue_asset,
            assigned_date=timezone.localdate() - timedelta(days=12),
            expected_return_date=timezone.localdate() - timedelta(days=3),
            assign_condition=Assignment.CONDITION_FAIR,
            notes="Overdue test item",
        )

        self.client.force_login(self.superadmin)
        rep = self.client.get(
            reverse("reports:assignment_report"),
            {"report_type": "overdue"},
        )
        self.assertEqual(rep.status_code, 200)
        self.assertEqual(rep.context["summary"]["total"], 1)
        self.assertEqual(rep.context["summary"]["overdue"], 1)
        self.assertContains(rep, overdue_assign.assignment_number)

        # Search by assignment_number
        search_rep = self.client.get(
            reverse("reports:assignment_report"),
            {"q": overdue_assign.assignment_number},
        )
        self.assertEqual(search_rep.context["summary"]["total"], 1)

        # CSV export includes Assignment #, Expected Return, Conditions, and Overdue status
        csv_resp = self.client.get(
            reverse("reports:assignment_export_csv"),
            {"status": "overdue"},
        )
        self.assertEqual(csv_resp.status_code, 200)
        csv_rows = list(csv.reader(io.StringIO(csv_resp.content.decode("utf-8-sig"))))
        self.assertEqual(csv_rows[0][0], "Assignment #")
        self.assertEqual(csv_rows[0][10], "Status")
        self.assertEqual(csv_rows[1][0], overdue_assign.assignment_number)
        self.assertEqual(csv_rows[1][10], "Overdue")

        xlsx_resp = self.client.get(
            reverse("reports:assignment_export_excel"),
            {"status": "overdue"},
        )
        self.assertEqual(xlsx_resp.status_code, 200)
        wb = load_workbook(io.BytesIO(xlsx_resp.content))
        ws = wb.active
        self.assertEqual(ws.cell(row=4, column=1).value, "Assignment #")
        self.assertEqual(ws.cell(row=5, column=1).value, overdue_assign.assignment_number)
        self.assertEqual(ws.cell(row=5, column=11).value, "Overdue")

        pdf_resp = self.client.get(
            reverse("reports:assignment_export_pdf"),
            {"status": "overdue"},
        )
        self.assertEqual(pdf_resp.status_code, 200)
        self.assertTrue(pdf_resp.content.startswith(b"%PDF-"))
