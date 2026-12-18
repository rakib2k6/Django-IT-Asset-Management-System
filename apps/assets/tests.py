from datetime import date

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from apps.assignments.models import Assignment
from apps.employees.models import Employee

from .models import Asset, AssetCategory

User = get_user_model()


class AssetBugFixTests(TestCase):
    def setUp(self):
        self.superuser = User.objects.create_superuser(
            username="asset_admin",
            email="asset_admin@example.com",
            first_name="Asset",
            last_name="Admin",
            password="pass",
        )
        self.category = AssetCategory.objects.create(name="Peripherals")

    def test_multiple_assets_with_blank_serial_number_allowed(self):
        self.client.force_login(self.superuser)
        for tag in ("PER-001", "PER-002"):
            resp = self.client.post(
                reverse("asset_create"),
                {
                    "asset_tag": tag,
                    "name": f"Mouse {tag}",
                    "category": self.category.pk,
                    "serial_number": "",
                    "status": "available",
                },
            )
            self.assertRedirects(resp, reverse("asset_list"))

        self.assertIsNone(Asset.objects.get(asset_tag="PER-001").serial_number)
        self.assertIsNone(Asset.objects.get(asset_tag="PER-002").serial_number)

    def test_negative_purchase_price_rejected(self):
        self.client.force_login(self.superuser)
        resp = self.client.post(
            reverse("asset_create"),
            {
                "asset_tag": "PER-NEG",
                "name": "Keyboard",
                "category": self.category.pk,
                "purchase_price": "-10.00",
                "status": "available",
            },
        )
        self.assertEqual(resp.status_code, 200)
        self.assertFormError(
            resp.context["form"], "purchase_price", "Purchase price cannot be negative."
        )

    def test_invalid_category_and_status_filters_do_not_crash(self):
        self.client.force_login(self.superuser)
        resp = self.client.get(
            reverse("asset_list"),
            {"category": "invalid-id", "status": "bogus"},
        )
        self.assertEqual(resp.status_code, 200)

    def test_delete_protected_asset_redirects_with_error_message(self):
        employee = Employee.objects.create(
            employee_id="EMP-902",
            first_name="Tariq",
            last_name="Islam",
            email="tariq@example.com",
            department="IT",
        )
        asset = Asset.objects.create(
            asset_tag="PER-PROT",
            name="Dock",
            category=self.category,
            status="assigned",
        )
        Assignment.objects.create(
            employee=employee,
            asset=asset,
            assigned_date=date.today(),
        )

        self.client.force_login(self.superuser)
        resp = self.client.post(
            reverse("asset_delete", args=[asset.pk]),
            follow=True,
        )
        self.assertEqual(resp.status_code, 200)
        self.assertTrue(Asset.objects.filter(pk=asset.pk).exists())
        self.assertContains(resp, "Cannot delete asset")

    def test_manual_status_change_blocked_while_active_assignment_or_repair_exists(self):
        employee = Employee.objects.create(
            employee_id="EMP-903",
            first_name="Nabil",
            last_name="Karim",
            email="nabil@example.com",
            department="Finance",
        )
        asset = Asset.objects.create(
            asset_tag="PER-LOCK",
            name="Monitor",
            category=self.category,
            status="assigned",
        )
        Assignment.objects.create(
            employee=employee,
            asset=asset,
            assigned_date=date.today(),
        )

        self.client.force_login(self.superuser)
        resp = self.client.post(
            reverse("asset_update", args=[asset.pk]),
            {
                "asset_tag": asset.asset_tag,
                "name": asset.name,
                "category": self.category.pk,
                "status": "available",
            },
        )
        self.assertEqual(resp.status_code, 200)
        self.assertTrue(resp.context["form"].errors.get("status"))
        asset.refresh_from_db()
        self.assertEqual(asset.status, "assigned")

    def test_manual_assigned_status_without_assignment_rejected(self):
        self.client.force_login(self.superuser)
        resp = self.client.post(
            reverse("asset_create"),
            {
                "asset_tag": "PER-NOASSIGN",
                "name": "Headset",
                "category": self.category.pk,
                "status": "assigned",
            },
        )
        self.assertEqual(resp.status_code, 200)
        self.assertTrue(resp.context["form"].errors.get("status"))
        self.assertFalse(Asset.objects.filter(asset_tag="PER-NOASSIGN").exists())

    def test_manual_status_change_blocked_while_open_maintenance_exists(self):
        from apps.maintenance.models import MaintenanceRecord

        asset = Asset.objects.create(
            asset_tag="PER-MAINT",
            name="Printer",
            category=self.category,
            status="maintenance",
        )
        MaintenanceRecord.objects.create(
            asset=asset,
            issue_title="Paper jam sensor",
            description="Replacing sensor",
            maintenance_type="repair",
            priority="medium",
            status="in_progress",
            reported_date=date.today(),
            created_by=self.superuser,
        )
        self.client.force_login(self.superuser)
        resp = self.client.post(
            reverse("asset_update", args=[asset.pk]),
            {
                "asset_tag": asset.asset_tag,
                "name": asset.name,
                "category": self.category.pk,
                "status": "available",
            },
        )
        self.assertEqual(resp.status_code, 200)
        self.assertTrue(resp.context["form"].errors.get("status"))
        asset.refresh_from_db()
        self.assertEqual(asset.status, "maintenance")


class AssetCategoryManagementTests(TestCase):
    def setUp(self):
        from django.contrib.auth.models import Permission

        self.superuser = User.objects.create_superuser(
            username="cat_super",
            email="cat_super@example.com",
            first_name="Cat",
            last_name="Super",
            password="pass",
        )
        self.asset_creator_only = User.objects.create_user(
            username="asset_only",
            email="asset_only@example.com",
            first_name="Asset",
            last_name="Only",
            password="pass",
        )
        self.asset_creator_only.user_permissions.add(
            *Permission.objects.filter(
                content_type__app_label="assets",
                codename__in=("view_asset", "add_asset", "change_asset"),
            )
        )
        self.cat_manager = User.objects.create_user(
            username="cat_manager",
            email="cat_mgr@example.com",
            first_name="Category",
            last_name="Manager",
            password="pass",
        )
        self.cat_manager.user_permissions.add(
            *Permission.objects.filter(
                content_type__app_label="assets",
                codename__in=(
                    "view_asset",
                    "add_asset",
                    "change_asset",
                    "view_assetcategory",
                    "add_assetcategory",
                    "change_assetcategory",
                ),
            )
        )
        self.active_cat = AssetCategory.objects.create(name="Laptops", description="Portable PCs")

    def test_category_defaults_trimming_and_case_insensitive_duplicates(self):
        from django.core.exceptions import ValidationError
        from .forms import AssetCategoryForm

        self.assertTrue(self.active_cat.is_active)
        self.assertEqual(self.active_cat.tag_prefix, "LAP")

        blank_form = AssetCategoryForm({"name": "   ", "tag_prefix": "   ", "description": "Blank"})
        self.assertFalse(blank_form.is_valid())
        self.assertIn("name", blank_form.errors)
        self.assertIn("tag_prefix", blank_form.errors)

        dup_form = AssetCategoryForm({"name": "  laptops  ", "tag_prefix": "lap", "description": "Dup"})
        self.assertFalse(dup_form.is_valid())
        self.assertIn("name", dup_form.errors)
        self.assertIn("tag_prefix", dup_form.errors)

        trimmed = AssetCategory(name="  Printers  ", tag_prefix=" prn ")
        trimmed.full_clean()
        self.assertEqual(trimmed.name, "Printers")
        self.assertEqual(trimmed.tag_prefix, "PRN")

        dup_model = AssetCategory(name="LAPTOPS", tag_prefix="LAP")
        with self.assertRaises(ValidationError) as ctx:
            dup_model.full_clean()
        self.assertIn("name", ctx.exception.message_dict)
        self.assertIn("tag_prefix", ctx.exception.message_dict)

    def test_inactive_category_asset_form_rules_create_and_edit(self):
        inactive_legacy = AssetCategory.objects.create(name="Legacy Tape", is_active=False)
        retired_cat = AssetCategory.objects.create(name="Old Thin Clients", is_active=True)
        asset = Asset.objects.create(
            asset_tag="CAT-AST-01",
            name="Thin Client 1",
            category=retired_cat,
            status="available",
        )
        retired_cat.is_active = False
        retired_cat.save(update_fields=["is_active"])

        self.client.force_login(self.superuser)

        # Create GET excludes inactive categories
        create_get = self.client.get(reverse("asset_create"))
        create_cat_ids = set(create_get.context["form"].fields["category"].queryset.values_list("pk", flat=True))
        self.assertIn(self.active_cat.pk, create_cat_ids)
        self.assertNotIn(retired_cat.pk, create_cat_ids)
        self.assertNotIn(inactive_legacy.pk, create_cat_ids)

        # Forged POST with inactive category rejected on asset_create
        forged_create = self.client.post(
            reverse("asset_create"),
            {
                "asset_tag": "CAT-BAD-01",
                "name": "Invalid Cat Asset",
                "category": retired_cat.pk,
                "status": "available",
            },
        )
        self.assertEqual(forged_create.status_code, 200)
        self.assertTrue(forged_create.context["form"].errors.get("category"))
        self.assertFalse(Asset.objects.filter(asset_tag="CAT-BAD-01").exists())

        # Valid create with active category succeeds
        ok_create = self.client.post(
            reverse("asset_create"),
            {
                "asset_tag": "CAT-OK-01",
                "name": "ThinkPad X13",
                "category": self.active_cat.pk,
                "status": "available",
            },
        )
        self.assertRedirects(ok_create, reverse("asset_list"))

        # Edit existing asset preserves its own current inactive category, rejects another inactive one
        edit_get = self.client.get(reverse("asset_update", args=[asset.pk]))
        edit_cat_ids = set(edit_get.context["form"].fields["category"].queryset.values_list("pk", flat=True))
        self.assertIn(retired_cat.pk, edit_cat_ids)
        self.assertNotIn(inactive_legacy.pk, edit_cat_ids)

        switch_other_inactive = self.client.post(
            reverse("asset_update", args=[asset.pk]),
            {
                "asset_tag": asset.asset_tag,
                "name": "Updated Name",
                "category": inactive_legacy.pk,
                "status": "available",
            },
        )
        self.assertEqual(switch_other_inactive.status_code, 200)
        self.assertTrue(switch_other_inactive.context["form"].errors.get("category"))

        keep_own_inactive = self.client.post(
            reverse("asset_update", args=[asset.pk]),
            {
                "asset_tag": asset.asset_tag,
                "name": "Thin Client Renamed",
                "category": retired_cat.pk,
                "status": "available",
            },
        )
        self.assertRedirects(keep_own_inactive, reverse("asset_list"))
        asset.refresh_from_db()
        self.assertEqual(asset.name, "Thin Client Renamed")
        self.assertEqual(asset.category_id, retired_cat.pk)

        # Switching existing asset from inactive category to active category works
        switch_active = self.client.post(
            reverse("asset_update", args=[asset.pk]),
            {
                "asset_tag": asset.asset_tag,
                "name": "Thin Client Upgraded",
                "category": self.active_cat.pk,
                "status": "available",
            },
        )
        self.assertRedirects(switch_active, reverse("asset_list"))
        asset.refresh_from_db()
        self.assertEqual(asset.category_id, self.active_cat.pk)

    def test_category_list_search_filter_pagination_and_permissions(self):
        for i in range(1, 18):
            AssetCategory.objects.create(
                name=f"Category-{i:02d}",
                is_active=(i <= 15),
            )

        # User without view_assetcategory is blocked (403)
        self.client.force_login(self.asset_creator_only)
        self.assertEqual(self.client.get(reverse("category_list")).status_code, 403)
        self.assertEqual(self.client.get(reverse("category_create")).status_code, 403)

        self.client.force_login(self.cat_manager)
        page2 = self.client.get(reverse("category_list"), {"page": 2})
        self.assertEqual(page2.status_code, 200)
        self.assertEqual(len(page2.context["categories"]), 3)  # 18 total -> 15 + 3

        inactive_only = self.client.get(reverse("category_list"), {"status": "inactive"})
        self.assertEqual(inactive_only.context["total_filtered"], 2)

        search_resp = self.client.get(reverse("category_list"), {"q": "Category-05"})
        self.assertEqual(search_resp.context["total_filtered"], 1)

    def test_category_create_update_toggle_status_and_audit_exactly_once(self):
        from apps.activity_logs.models import AuditLog

        asset = Asset.objects.create(
            asset_tag="CAT-FK-01",
            name="Protected Asset",
            category=self.active_cat,
            status="available",
        )
        self.client.force_login(self.cat_manager)

        # Full-page create
        create_resp = self.client.post(
            reverse("category_create"),
            {"name": "Servers", "tag_prefix": "srv", "description": "Rackmount servers"},
        )
        self.assertRedirects(create_resp, reverse("category_list"))
        created = AssetCategory.objects.get(name="Servers")
        self.assertEqual(created.tag_prefix, "SRV")
        self.assertEqual(
            AuditLog.objects.filter(module="Category", action=AuditLog.ACTION_CREATE, object_id=created.pk).count(),
            1,
        )

        # Edit
        update_resp = self.client.post(
            reverse("category_update", args=[created.pk]),
            {"name": "Enterprise Servers", "tag_prefix": "ESRV", "description": "Updated"},
        )
        self.assertRedirects(update_resp, reverse("category_list"))
        created.refresh_from_db()
        self.assertEqual(created.name, "Enterprise Servers")
        self.assertEqual(created.tag_prefix, "ESRV")
        update_log = AuditLog.objects.get(module="Category", action=AuditLog.ACTION_UPDATE, object_id=created.pk)
        self.assertEqual(update_log.changes["name"], {"old": "Servers", "new": "Enterprise Servers"})

        # Deactivate category with linked asset -> preserves FK
        toggle_get = self.client.get(reverse("category_toggle_status", args=[self.active_cat.pk]))
        self.assertEqual(toggle_get.status_code, 200)
        self.assertContains(toggle_get, "1")

        deact_resp = self.client.post(reverse("category_toggle_status", args=[self.active_cat.pk]))
        self.assertRedirects(deact_resp, reverse("category_list"))
        self.active_cat.refresh_from_db()
        self.assertFalse(self.active_cat.is_active)
        asset.refresh_from_db()
        self.assertEqual(asset.category_id, self.active_cat.pk)

        # Reactivate
        react_resp = self.client.post(reverse("category_toggle_status", args=[self.active_cat.pk]))
        self.assertRedirects(react_resp, reverse("category_list"))
        self.active_cat.refresh_from_db()
        self.assertTrue(self.active_cat.is_active)
        self.assertEqual(
            AuditLog.objects.filter(module="Category", action=AuditLog.ACTION_UPDATE, object_id=self.active_cat.pk).count(),
            2,
        )

    def test_quick_create_endpoint_security_validation_and_audit(self):
        from django.test import Client
        from apps.activity_logs.models import AuditLog

        url = reverse("category_quick_create")

        # Unauthenticated redirects to login
        self.assertRedirects(self.client.post(url, {"name": "Unauth"}), f"{reverse('accounts:login')}?next={url}")

        # User with add_asset only -> 403
        self.client.force_login(self.asset_creator_only)
        self.assertEqual(self.client.post(url, {"name": "BlockedCat"}).status_code, 403)

        # Permitted user: GET -> 405
        self.client.force_login(self.cat_manager)
        self.assertEqual(self.client.get(url).status_code, 405)

        # CSRF enforced
        csrf_client = Client(enforce_csrf_checks=True)
        csrf_client.force_login(self.cat_manager)
        self.assertEqual(csrf_client.post(url, {"name": "NoCsrf"}).status_code, 403)

        # Blank name -> 400 JSON errors
        bad_resp = self.client.post(url, {"name": "   "})
        self.assertEqual(bad_resp.status_code, 400)
        self.assertFalse(bad_resp.json()["ok"])
        self.assertIn("name", bad_resp.json()["errors"])

        # Case-insensitive duplicate -> 400 JSON errors
        dup_resp = self.client.post(url, {"name": "laptops", "tag_prefix": "LAP"})
        self.assertEqual(dup_resp.status_code, 400)
        self.assertIn("name", dup_resp.json()["errors"])
        self.assertIn("tag_prefix", dup_resp.json()["errors"])

        # Valid POST -> 201 JSON, ignores forged is_active=false, logs exactly once
        ok_resp = self.client.post(
            url,
            {
                "name": "Docking Stations",
                "tag_prefix": "dck",
                "description": "USB-C docks",
                "is_active": "false",
            },
        )
        self.assertEqual(ok_resp.status_code, 201)
        payload = ok_resp.json()
        self.assertTrue(payload["ok"])
        self.assertEqual(payload["category"]["name"], "Docking Stations")
        self.assertEqual(payload["category"]["tag_prefix"], "DCK")

        created = AssetCategory.objects.get(pk=payload["category"]["id"])
        self.assertTrue(created.is_active)
        self.assertEqual(
            AuditLog.objects.filter(module="Category", action=AuditLog.ACTION_CREATE, object_id=created.pk).count(),
            1,
        )

    def test_modal_visibility_option_a_sidebar_and_permission_matrix(self):
        # User with add_asset only -> no modal/Add Category button and no Asset Categories sidebar link
        self.client.force_login(self.asset_creator_only)
        no_cat_form = self.client.get(reverse("asset_create"))
        self.assertEqual(no_cat_form.status_code, 200)
        self.assertNotContains(no_cat_form, 'id="addCategoryModal"')
        self.assertNotContains(no_cat_form, reverse("category_list"))

        # Permitted user sees Add Category button/modal on Add & Edit Asset + Option A sidebar sublink
        self.client.force_login(self.cat_manager)
        add_form_resp = self.client.get(reverse("asset_create"))
        self.assertContains(add_form_resp, 'id="addCategoryModal"')
        self.assertContains(add_form_resp, 'id="quickCategoryForm"')
        self.assertContains(add_form_resp, reverse("category_quick_create"))
        self.assertContains(add_form_resp, reverse("category_list"))
        self.assertContains(add_form_resp, 'class="sidebar-sublink')

        asset = Asset.objects.create(
            asset_tag="CAT-EDIT-01",
            name="Monitor 24",
            category=self.active_cat,
            status="available",
        )
        edit_form_resp = self.client.get(reverse("asset_update", args=[asset.pk]))
        self.assertContains(edit_form_resp, 'id="addCategoryModal"')

        cat_list_resp = self.client.get(reverse("category_list"))
        self.assertEqual(cat_list_resp.status_code, 200)
        self.assertContains(cat_list_resp, "Asset Categories")

        # Permission matrix assignment & View dependency rule
        self.client.force_login(self.superuser)
        normal = User.objects.create_user(
            username="cat_matrix_user",
            email="cat_matrix@example.com",
            password="pass",
        )
        dep_fail = self.client.post(
            reverse("accounts:user_permissions", args=[normal.pk]),
            {"permissions": ["assets.add_assetcategory"]},
        )
        self.assertEqual(dep_fail.status_code, 200)
        self.assertContains(dep_fail, "View permission is required")

        grant_ok = self.client.post(
            reverse("accounts:user_permissions", args=[normal.pk]),
            {"permissions": ["assets.view_assetcategory", "assets.add_assetcategory"]},
        )
        self.assertRedirects(grant_ok, reverse("accounts:user_list"))
        normal = User.objects.get(pk=normal.pk)
        self.assertTrue(normal.has_perm("assets.view_assetcategory"))
        self.assertTrue(normal.has_perm("assets.add_assetcategory"))
        self.assertFalse(normal.has_perm("assets.change_assetcategory"))


class AssetFormTagGenerationAndNsnTests(TestCase):
    def setUp(self):
        from django.contrib.auth.models import Permission

        self.superuser = User.objects.create_superuser(
            username="tag_admin",
            email="tag_admin@example.com",
            first_name="Tag",
            last_name="Admin",
            password="pass",
        )
        self.viewer_only = User.objects.create_user(
            username="tag_viewer",
            email="tag_viewer@example.com",
            password="pass",
        )
        self.viewer_only.user_permissions.add(
            Permission.objects.get(content_type__app_label="assets", codename="view_asset")
        )
        self.laptop = AssetCategory.objects.create(name="Laptop", tag_prefix="LAP")
        self.desktop = AssetCategory.objects.create(name="Desktop", tag_prefix="DES")

    def test_asset_form_field_order_and_ui_controls(self):
        from .forms import AssetForm

        form = AssetForm()
        self.assertEqual(
            list(form.fields.keys()),
            [
                "category",
                "name",
                "brand",
                "model_number",
                "serial_number",
                "asset_tag",
                "purchase",
                "purchase_price",
                "status",
                "description",
                "nsn",
            ],
        )

        self.client.force_login(self.superuser)
        resp = self.client.get(reverse("asset_create"))
        self.assertEqual(resp.status_code, 200)
        html = resp.content.decode("utf-8")
        # Visual / DOM field sequence verification
        cat_pos = html.index('id="id_category"')
        name_pos = html.index('id="id_name"')
        brand_pos = html.index('id="id_brand"')
        model_pos = html.index('id="id_model_number"')
        nsn_pos = html.index('id="id_nsn"')
        serial_pos = html.index('id="id_serial_number"')
        tag_pos = html.index('id="id_asset_tag"')
        gen_pos = html.index('id="generateTagBtn"')
        pur_pos = html.index('id="id_purchase"')
        price_pos = html.index('id="id_purchase_price"')
        status_pos = html.index('id="id_status"')
        desc_pos = html.index('id="id_description"')
        self.assertTrue(
            cat_pos < name_pos < brand_pos < model_pos < nsn_pos < serial_pos < tag_pos < gen_pos < pur_pos < price_pos < status_pos < desc_pos
        )
        self.assertIn("initScopedEnterNavigation", html)
        self.assertIn('id="nsnConfirmModal"', html)

    def test_sequential_tag_generation_gap_recovery_and_custom_prefix(self):
        from .services import generate_next_asset_tag

        self.assertEqual(generate_next_asset_tag(self.laptop), "LAP-001")

        # Create LAP-001, LAP-002, LAP-004 -> gap at LAP-003
        Asset.objects.create(asset_tag="LAP-001", name="L1", category=self.laptop, status="available")
        Asset.objects.create(asset_tag="LAP-002", name="L2", category=self.laptop, status="available")
        Asset.objects.create(asset_tag="LAP-004", name="L4", category=self.laptop, status="available")

        self.assertEqual(generate_next_asset_tag(self.laptop), "LAP-003")
        Asset.objects.create(asset_tag="LAP-003", name="L3", category=self.laptop, status="available")
        self.assertEqual(generate_next_asset_tag(self.laptop), "LAP-005")

        # New dynamic category added without code changes
        projector = AssetCategory.objects.create(name="Projector", tag_prefix="pro")
        self.assertEqual(projector.tag_prefix, "PRO")
        self.assertEqual(generate_next_asset_tag(projector), "PRO-001")

    def test_generate_tag_endpoint_permissions_csrf_and_inactive_guard(self):
        from django.test import Client

        url = reverse("asset_generate_tag")
        self.assertRedirects(
            self.client.post(url, {"category_id": self.laptop.pk}),
            f"{reverse('accounts:login')}?next={url}",
        )

        self.client.force_login(self.viewer_only)
        self.assertEqual(self.client.post(url, {"category_id": self.laptop.pk}).status_code, 403)

        self.client.force_login(self.superuser)
        self.assertEqual(self.client.get(url).status_code, 405)

        csrf_client = Client(enforce_csrf_checks=True)
        csrf_client.force_login(self.superuser)
        self.assertEqual(csrf_client.post(url, {"category_id": self.laptop.pk}).status_code, 403)

        resp = self.client.post(url, {"category_id": self.desktop.pk})
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.json()["asset_tag"], "DES-001")

        # Inactive category rejected
        self.desktop.is_active = False
        self.desktop.save(update_fields=["is_active"])
        inactive_resp = self.client.post(url, {"category_id": self.desktop.pk})
        self.assertEqual(inactive_resp.status_code, 400)
        self.assertFalse(inactive_resp.json()["ok"])

    def test_manual_tag_case_insensitive_duplicate_and_prefix_rename_preservation(self):
        Asset.objects.create(asset_tag="LAP-001", name="Original", category=self.laptop, status="available")

        self.client.force_login(self.superuser)
        dup_resp = self.client.post(
            reverse("asset_create"),
            {
                "category": self.laptop.pk,
                "name": "Duplicate Attempt",
                "asset_tag": "  lap-001 ",
                "status": "available",
            },
        )
        self.assertEqual(dup_resp.status_code, 200)
        self.assertTrue(dup_resp.context["form"].errors.get("asset_tag"))

        # Changing Category prefix preserves existing asset tags
        self.laptop.tag_prefix = "LTP"
        self.laptop.save(update_fields=["tag_prefix"])
        self.assertTrue(Asset.objects.filter(asset_tag="LAP-001").exists())

        # Editing existing asset preserves its existing tag unless user explicitly edits it
        asset = Asset.objects.get(asset_tag="LAP-001")
        edit_resp = self.client.post(
            reverse("asset_update", args=[asset.pk]),
            {
                "category": self.laptop.pk,
                "name": "Updated Laptop",
                "asset_tag": asset.asset_tag,
                "status": "available",
            },
        )
        self.assertRedirects(edit_resp, reverse("asset_list"))
        asset.refresh_from_db()
        self.assertEqual(asset.asset_tag, "LAP-001")
        self.assertEqual(asset.name, "Updated Laptop")

    def test_nsn_toggle_lifecycle_storage_and_display(self):
        self.client.force_login(self.superuser)

        # Create multiple NSN assets -> has_serial_number=False, serial_number=None (never "NSN" string)
        for idx, tag in enumerate(("LAP-001", "LAP-002"), start=1):
            resp = self.client.post(
                reverse("asset_create"),
                {
                    "category": self.laptop.pk,
                    "name": f"NSN Laptop {idx}",
                    "serial_number": "IGNORED-IF-NSN",
                    "nsn": "on",
                    "asset_tag": tag,
                    "status": "available",
                },
            )
            self.assertRedirects(resp, reverse("asset_list"))

        a1 = Asset.objects.get(asset_tag="LAP-001")
        a2 = Asset.objects.get(asset_tag="LAP-002")
        self.assertFalse(a1.has_serial_number)
        self.assertIsNone(a1.serial_number)
        self.assertFalse(a2.has_serial_number)
        self.assertIsNone(a2.serial_number)

        # List, Detail, and Report display NSN clearly
        self.assertContains(self.client.get(reverse("asset_list")), "NSN")
        self.assertContains(self.client.get(reverse("asset_detail", args=[a1.pk])), "NSN (No Serial Number)")

        # Edit NSN asset to supply a real serial number (NSN OFF)
        off_resp = self.client.post(
            reverse("asset_update", args=[a1.pk]),
            {
                "category": self.laptop.pk,
                "name": "Now With Serial",
                "serial_number": "SN-REAL-999",
                "asset_tag": a1.asset_tag,
                "status": "available",
            },
        )
        self.assertRedirects(off_resp, reverse("asset_list"))
        a1.refresh_from_db()
        self.assertTrue(a1.has_serial_number)
        self.assertEqual(a1.serial_number, "SN-REAL-999")

        # Edit again to enable NSN -> clears serial number cleanly
        on_resp = self.client.post(
            reverse("asset_update", args=[a1.pk]),
            {
                "category": self.laptop.pk,
                "name": "Cleared Back To NSN",
                "nsn": "on",
                "serial_number": "SN-REAL-999",
                "asset_tag": a1.asset_tag,
                "status": "available",
            },
        )
        self.assertRedirects(on_resp, reverse("asset_list"))
        a1.refresh_from_db()
        self.assertFalse(a1.has_serial_number)
        self.assertIsNone(a1.serial_number)

        # Report export shows NSN for NSN asset
        import csv
        import io

        csv_resp = self.client.get(reverse("reports:asset_export_csv"))
        self.assertEqual(csv_resp.status_code, 200)
        rows = list(csv.reader(io.StringIO(csv_resp.content.decode("utf-8-sig"))))
        serial_col_values = {r[0]: r[5] for r in rows[1:]}
        self.assertEqual(serial_col_values["LAP-001"], "NSN")

    def test_concurrent_asset_save_integrity_error_handled_without_500(self):
        from unittest.mock import patch
        from django.db import IntegrityError

        self.client.force_login(self.superuser)
        with patch.object(Asset, "save", side_effect=IntegrityError("Simulated concurrent tag insert")):
            resp = self.client.post(
                reverse("asset_create"),
                {
                    "category": self.laptop.pk,
                    "name": "Race Asset",
                    "asset_tag": "LAP-099",
                    "status": "available",
                },
            )
        self.assertEqual(resp.status_code, 200)
        self.assertTrue(resp.context["form"].errors.get("asset_tag"))
        self.assertFalse(Asset.objects.filter(asset_tag="LAP-099").exists())
