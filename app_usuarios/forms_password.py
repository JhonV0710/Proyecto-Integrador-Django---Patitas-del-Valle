from django.contrib.auth.forms import (
    PasswordResetForm,
    SetPasswordForm,
)


class FormularioRestablecimiento(PasswordResetForm):
    """Formulario para solicitar el restablecimiento de contraseña."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        self.fields["email"].label = "Correo electrónico"

        self.fields["email"].widget.attrs.update({
            "class": "form-control",
            "placeholder": "Ingresa tu correo electrónico",
            "autocomplete": "email",
            "autofocus": True,
        })


class FormularioNuevaContrasena(SetPasswordForm):
    """Formulario para establecer una contraseña nueva."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        self.fields["new_password1"].label = "Nueva contraseña"
        self.fields["new_password2"].label = "Confirmar nueva contraseña"

        self.fields["new_password1"].widget.attrs.update({
            "class": "form-control",
            "placeholder": "Ingresa tu nueva contraseña",
            "autocomplete": "new-password",
            "autofocus": True,
        })

        self.fields["new_password2"].widget.attrs.update({
            "class": "form-control",
            "placeholder": "Repite tu nueva contraseña",
            "autocomplete": "new-password",
        })