from django import forms

from .models import ContactMessage


class ContactMessageFilterForm(forms.Form):
    status = forms.ChoiceField(
        required=False,
        choices=(("", "Tous les statuts"), *ContactMessage.Status.choices),
        label="Statut",
    )
    subject = forms.ChoiceField(
        required=False,
        choices=(("", "Tous les sujets"), *ContactMessage.Subject.choices),
        label="Sujet",
    )
    q = forms.CharField(
        required=False,
        label="Rechercher",
        widget=forms.TextInput(attrs={"type": "search", "placeholder": "Nom, e-mail ou message"}),
    )

    def filter_queryset(self, queryset):
        if self.cleaned_data.get("status"):
            queryset = queryset.filter(status=self.cleaned_data["status"])
        if self.cleaned_data.get("subject"):
            queryset = queryset.filter(subject=self.cleaned_data["subject"])
        query = self.cleaned_data.get("q", "").strip()
        if query:
            from django.db.models import Q
            queryset = queryset.filter(
                Q(name__icontains=query)
                | Q(email__icontains=query)
                | Q(organization__icontains=query)
                | Q(message__icontains=query)
            )
        return queryset


class ContactMessageStatusForm(forms.ModelForm):
    class Meta:
        model = ContactMessage
        fields = ("status",)
        labels = {"status": "Suivi de la demande"}


class ContactForm(forms.ModelForm):
    privacy_consent = forms.BooleanField(
        label="J’accepte que NIVOX utilise ces informations pour répondre à ma demande.",
        required=True,
        error_messages={"required": "Votre accord est nécessaire pour traiter la demande."},
    )
    website = forms.CharField(
        required=False,
        label="Laissez ce champ vide",
        widget=forms.TextInput(
            attrs={
                "tabindex": "-1",
                "autocomplete": "off",
                "aria-hidden": "true",
            }
        ),
    )

    class Meta:
        model = ContactMessage
        fields = ("name", "email", "organization", "phone", "subject", "message")
        widgets = {
            "name": forms.TextInput(attrs={"autocomplete": "name", "maxlength": 120}),
            "email": forms.EmailInput(attrs={"autocomplete": "email", "maxlength": 254}),
            "organization": forms.TextInput(
                attrs={"autocomplete": "organization", "maxlength": 160}
            ),
            "phone": forms.TextInput(
                attrs={"type": "tel", "autocomplete": "tel", "maxlength": 32}
            ),
            "subject": forms.Select(),
            "message": forms.Textarea(attrs={"rows": 5, "maxlength": 5000}),
        }
        labels = {
            "name": "Votre nom",
            "email": "Votre adresse e-mail",
            "organization": "Entreprise ou organisation",
            "phone": "Téléphone (facultatif)",
            "subject": "Votre besoin",
            "message": "Parlez-nous de votre projet",
        }
        error_messages = {
            "name": {"required": "Indiquez votre nom."},
            "email": {"required": "Indiquez une adresse e-mail pour vous répondre."},
            "subject": {"required": "Choisissez le sujet de votre demande."},
            "message": {"required": "Décrivez votre besoin en quelques mots."},
        }

    def clean_name(self):
        return " ".join(self.cleaned_data["name"].split())

    def clean_website(self):
        website = self.cleaned_data.get("website", "")
        if website:
            raise forms.ValidationError("Ce champ doit rester vide.")
        return website

    def clean_message(self):
        message = self.cleaned_data["message"].strip()
        if len(message) < 10:
            raise forms.ValidationError("Ajoutez quelques détails (10 caractères minimum).")
        return message
