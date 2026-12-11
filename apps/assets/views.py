
from django.contrib import messages
from django.contrib.auth.decorators import login_required, permission_required
from django.db.models import ProtectedError, Q
from django.shortcuts import render, redirect, get_object_or_404
from .models import Asset, AssetCategory
from .forms import AssetForm


@login_required
@permission_required("assets.view_asset", raise_exception=True)
def asset_list(request):
    assets = Asset.objects.select_related("category").all()

    # Search
    search_query = request.GET.get("q", "").strip()

    if search_query:
        assets = assets.filter(
            Q(asset_tag__icontains=search_query) |
            Q(name__icontains=search_query) |
            Q(brand__icontains=search_query) |
            Q(model_number__icontains=search_query) |
            Q(serial_number__icontains=search_query)
        )

    # Status Filter
    selected_status = request.GET.get("status", "").strip()
    valid_statuses = {choice[0] for choice in Asset.STATUS_CHOICES}

    if selected_status:
        if selected_status in valid_statuses:
            assets = assets.filter(status=selected_status)
        else:
            messages.warning(request, "Invalid asset status filter ignored.")
            selected_status = ""

    # Category Filter
    selected_category = request.GET.get("category", "").strip()

    if selected_category:
        if selected_category.isdigit():
            assets = assets.filter(category_id=int(selected_category))
        else:
            messages.warning(request, "Invalid category filter ignored.")
            selected_category = ""

    categories = AssetCategory.objects.all()

    context = {
        "assets": assets,
        "total_assets": assets.count(),
        "categories": categories,
        "search_query": search_query,
        "selected_status": selected_status,
        "selected_category": selected_category,
        "status_choices": Asset.STATUS_CHOICES,
    }

    return render(request, "assets/asset_list.html", context)


@login_required
@permission_required("assets.add_asset", raise_exception=True)
def asset_create(request):
    if request.method == "POST":
        form = AssetForm(request.POST)

        if form.is_valid():
            asset = form.save()
            messages.success(request, f"Asset '{asset.asset_tag}' created successfully.")
            return redirect("asset_list")
    else:
        form = AssetForm()

    context = {
        "form": form,
        "title": "Add New Asset",
    }

    return render(request, "assets/asset_form.html", context)


@login_required
@permission_required("assets.change_asset", raise_exception=True)
def asset_update(request, pk):
    asset = get_object_or_404(Asset, pk=pk)

    if request.method == "POST":
        form = AssetForm(request.POST, instance=asset)

        if form.is_valid():
            updated = form.save()
            messages.success(request, f"Asset '{updated.asset_tag}' updated successfully.")
            return redirect("asset_list")
    else:
        form = AssetForm(instance=asset)

    context = {
        "form": form,
        "title": "Update Asset",
        "asset": asset,
    }

    return render(request, "assets/asset_form.html", context)


@login_required
@permission_required("assets.delete_asset", raise_exception=True)
def asset_delete(request, pk):
    asset = get_object_or_404(Asset, pk=pk)

    if request.method == "POST":
        asset_tag = asset.asset_tag
        try:
            asset.delete()
        except ProtectedError:
            messages.error(
                request,
                f"Cannot delete asset '{asset_tag}' because assignment or maintenance history exists. Mark it as Retired instead.",
            )
            return redirect("asset_list")

        messages.success(request, f"Asset '{asset_tag}' deleted successfully.")
        return redirect("asset_list")

    context = {
        "asset": asset,
        "title": "Delete Asset",
    }

    return render(request, "assets/asset_confirm_delete.html", context)

