from django import forms
from django.contrib.auth import get_user_model, password_validation
from django.contrib.auth.models import Group
from django.core.exceptions import ValidationError
from django.db.models import Q

from apps.core.permissions import SUPER_ADMIN
from apps.core.models import SiteSettings

User = get_user_model()
def assignable_roles():
    return Group.objects.exclude(name=SUPER_ADMIN).order_by("name")


class SiteSettingsForm(forms.ModelForm):
    class Meta:
        model = SiteSettings
        fields = (
            "phone_primary", "phone_secondary", "whatsapp_phone",
            "email_general", "email_commercial", "email_support",
        )
        widgets = {
            "phone_primary": forms.TextInput(attrs={"autocomplete": "tel"}),
            "phone_secondary": forms.TextInput(attrs={"autocomplete": "tel"}),
            "whatsapp_phone": forms.TextInput(attrs={"autocomplete": "tel"}),
        }
        help_texts = {
            "email_general": "Destinataire par défaut des demandes et des demandes classées « Autre ». Les e-mails commerciaux ou support prennent le relais si leur adresse est renseignée.",
            "email_commercial": "Reçoit les demandes « Site web ou application » et « Communication ou design ». Si vide, l’e-mail général est utilisé.",
            "email_support": "Reçoit les demandes « Infrastructure ou sécurité » et « IA, données ou formation ». Si vide, l’e-mail général est utilisé.",
        }

    def clean_phone_primary(self):
        return self._clean_phone("phone_primary")

    def clean_phone_secondary(self):
        return self._clean_phone("phone_secondary")

    def clean_whatsapp_phone(self):
        value = self._clean_phone("whatsapp_phone")
        if value:
            if not value.lstrip().startswith("+"):
                raise ValidationError("Ajoutez l’indicatif international, par exemple +269.")
            digits = "".join(character for character in value if character.isdigit())
            if not 8 <= len(digits) <= 15:
                raise ValidationError("Utilisez un numéro international valide (8 à 15 chiffres).")
            return "+" + digits
        return value

    def _clean_phone(self, field):
        value = self.cleaned_data.get(field, "").strip()
        if value and not all(character.isdigit() or character in "+ ().-" for character in value):
            raise ValidationError("Saisissez un numéro de téléphone valide.")
        return value


class UserCreateForm(forms.ModelForm):
    password1 = forms.CharField(label="Mot de passe", widget=forms.PasswordInput, strip=False)
    password2 = forms.CharField(label="Confirmer le mot de passe", widget=forms.PasswordInput, strip=False)
    roles = forms.ModelMultipleChoiceField(
        label="Rôles", queryset=assignable_roles(),
        required=False, widget=forms.CheckboxSelectMultiple,
    )

    class Meta:
        model = User
        fields = ("first_name", "last_name", "username", "email", "is_active")
        labels = {"first_name": "Prénom", "last_name": "Nom", "username": "Nom d’utilisateur", "email": "Adresse e-mail", "is_active": "Compte actif"}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["first_name"].required = True
        self.fields["last_name"].required = True
        self.fields["email"].required = True
        self.fields["roles"].required = True

    def clean(self):
        data = super().clean()
        first, second = data.get("password1"), data.get("password2")
        if first and second and first != second:
            self.add_error("password2", "Les mots de passe ne correspondent pas.")
        if first:
            password_validation.validate_password(first, self.instance)
        return data

    def save(self, commit=True):
        user = super().save(commit=False)
        user.is_staff = True
        user.is_superuser = False
        user.set_password(self.cleaned_data["password1"])
        if commit:
            user.save()
            self.save_m2m()
            user.groups.set(self.cleaned_data["roles"])
        return user


class UserUpdateForm(forms.ModelForm):
    roles = forms.ModelMultipleChoiceField(
        label="Rôles", queryset=assignable_roles(),
        required=False, widget=forms.CheckboxSelectMultiple,
    )
    new_password = forms.CharField(
        label="Nouveau mot de passe (facultatif)", required=False,
        widget=forms.PasswordInput,
        help_text="Laissez vide pour conserver le mot de passe actuel.",
    )

    class Meta:
        model = User
        fields = ("first_name", "last_name", "username", "email", "is_active")
        labels = {"first_name": "Prénom", "last_name": "Nom", "username": "Nom d’utilisateur", "email": "Adresse e-mail", "is_active": "Compte actif"}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["first_name"].required = True
        self.fields["last_name"].required = True
        self.fields["email"].required = True
        self.fields["roles"].required = not self.instance.is_superuser
        if self.instance.pk:
            self.fields["roles"].initial = self.instance.groups.exclude(name=SUPER_ADMIN)

    def clean_new_password(self):
        password = self.cleaned_data.get("new_password")
        if password:
            password_validation.validate_password(password, self.instance)
        return password

    def clean(self):
        data = super().clean()
        if self.instance.is_superuser and data.get("is_active") is False:
            if self.instance.pk == getattr(self, "current_actor_pk", None):
                self.add_error("is_active", "Vous ne pouvez pas désactiver votre propre compte Super Administrateur.")
            elif not User.objects.filter(is_active=True, is_superuser=True).exclude(pk=self.instance.pk).exists():
                self.add_error("is_active", "Le dernier Super Administrateur actif doit rester disponible.")
        return data

    def save(self, commit=True):
        user = super().save(commit=False)
        if user.is_superuser:
            user.is_active = True
            user.is_staff = True
        password = self.cleaned_data.get("new_password")
        if password:
            user.set_password(password)
        if commit:
            user.save()
            roles = self.cleaned_data["roles"]
            if user.is_superuser:
                roles = list(roles) + list(user.groups.filter(name=SUPER_ADMIN))
            user.groups.set(roles)
        return user


class UserListFilterForm(forms.Form):
    q = forms.CharField(
        required=False,
        label="Rechercher",
        widget=forms.TextInput(attrs={
            "type": "search",
            "placeholder": "Nom, identifiant ou e-mail",
        }),
    )
    status = forms.ChoiceField(required=False, label="Statut", choices=(("", "Tous les statuts"), ("active", "Actifs"), ("inactive", "Désactivés")))
    role = forms.ModelChoiceField(required=False, label="Rôle", queryset=assignable_roles())

    def filter_queryset(self, queryset):
        query = self.cleaned_data.get("q", "").strip()
        if query:
            queryset = queryset.filter(Q(first_name__icontains=query) | Q(last_name__icontains=query) | Q(username__icontains=query) | Q(email__icontains=query))
        status = self.cleaned_data.get("status")
        if status == "active":
            queryset = queryset.filter(is_active=True)
        elif status == "inactive":
            queryset = queryset.filter(is_active=False)
        role = self.cleaned_data.get("role")
        if role:
            queryset = queryset.filter(groups=role)
        return queryset


class RoleAssignmentForm(forms.Form):
    roles = forms.ModelMultipleChoiceField(
        label="Rôles", queryset=assignable_roles(),
        required=False, widget=forms.CheckboxSelectMultiple,
    )


def protect_last_superuser(actor, target, new_is_active=None):
    if not target.is_superuser:
        return
    if target.pk == actor.pk and new_is_active is False:
        raise ValidationError("Vous ne pouvez pas désactiver votre propre compte Super Administrateur.")
    if new_is_active is False and User.objects.filter(is_active=True, is_superuser=True).exclude(pk=target.pk).count() == 0:
        raise ValidationError("Le dernier Super Administrateur actif doit rester disponible.")
