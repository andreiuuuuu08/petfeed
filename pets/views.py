from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect, render

from common.auth import admin_required
from pets.forms import PetForm
from pets.models import Pet


@admin_required
def pets_view(request):
    if request.method == "POST":
        form = PetForm(request.POST, request.FILES)
        if form.is_valid():
            form.save()
            return redirect("pets")
    else:
        form = PetForm()

    return render(
        request,
        "pets/pets.html",
        {
            "form": form,
            "pets": Pet.objects.all(),
        },
    )


@admin_required
def pet_edit_view(request, pet_id: int):
    pet = get_object_or_404(Pet, id=pet_id)
    delete_error = ""

    if request.method == "POST":
        form_type = request.POST.get("form_type", "update")
        if form_type == "delete":
            confirm_checked = str(request.POST.get("confirm_delete", "")).lower() in {"1", "true", "yes", "on"}
            confirm_name = str(request.POST.get("confirm_pet_name", "")).strip()

            if not confirm_checked:
                delete_error = "Please confirm pet deletion by checking the confirmation box."
                form = PetForm(instance=pet)
            elif confirm_name != pet.name:
                delete_error = f"Type the exact pet name '{pet.name}' to confirm deletion."
                form = PetForm(instance=pet)
            else:
                deleted_name = pet.name
                pet.delete()
                messages.success(request, f"Deleted pet profile for {deleted_name}.")
                return redirect("pets")
        else:
            form = PetForm(request.POST, request.FILES, instance=pet)
            if form.is_valid():
                form.save()
                messages.success(request, f"Updated profile for {pet.name}.")
                return redirect("pets")
    else:
        form = PetForm(instance=pet)

    return render(
        request,
        "pets/pet_edit.html",
        {
            "form": form,
            "pet": pet,
            "delete_error": delete_error,
        },
    )
