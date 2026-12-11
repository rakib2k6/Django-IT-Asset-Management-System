from django.contrib.auth.decorators import login_required, permission_required
from django.shortcuts import render


@login_required
@permission_required("maintenance.view_maintenancerecord", raise_exception=True)
def maintenance_list(request):
    return render(request, "maintenance/maintenance_list.html")
