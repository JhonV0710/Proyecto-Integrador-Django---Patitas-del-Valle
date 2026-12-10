from django.shortcuts import render


def inicio(request):

    # Página principal del proyecto
    return render(request, "inicio.html")