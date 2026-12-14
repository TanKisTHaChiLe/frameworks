def portal(request):
    return {
        "portal_name": "Учебный портал",
        "is_material_manager": request.user.has_perm("materials.change_material"),
    }
