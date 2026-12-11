
from django.contrib.auth.decorators import login_required, permission_required
from django.shortcuts import render, redirect, get_object_or_404
from .models import Asset
from .forms import AssetForm
from django.db.models import Q
from .models import Asset, AssetCategory



@login_required
@permission_required("assets.view_asset", raise_exception=True)
def asset_list(request):
    assets = Asset.objects.select_related("category").all()

    # Search
    search_query = request.GET.get("q", "")

    if search_query:
        assets = assets.filter(
            Q(asset_tag__icontains=search_query) |
            Q(name__icontains=search_query) |
            Q(brand__icontains=search_query) |
            Q(model_number__icontains=search_query) |
            Q(serial_number__icontains=search_query)
        )

    # Status Filter
    selected_status = request.GET.get("status", "")

    if selected_status:
        assets = assets.filter(status=selected_status)

    # Category Filter
    selected_category = request.GET.get("category", "")

    if selected_category:
        assets = assets.filter(category_id=selected_category)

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
            form.save()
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
            form.save()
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
        asset.delete()
        return redirect("asset_list")

    context = {
        "asset": asset,
        "title": "Delete Asset",
    }

    return render(request, "assets/asset_confirm_delete.html", context)

