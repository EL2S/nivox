from django import forms
from django.db.models import Q

from .models import Company, CompanyMedia, CompanyOffer, CommercialInquiry, Sector


class SectorForm(forms.ModelForm):
    class Meta:
        model = Sector
        fields = ("name", "description", "display_order", "is_active")
        widgets = {"description": forms.TextInput(attrs={"maxlength": "240"})}


class CompanyForm(forms.ModelForm):
    class Meta:
        model = Company
        fields = (
            "name", "sector", "summary", "description", "history", "activities",
            "logo", "cover", "cover_alt", "city", "country", "public_email",
            "public_phone", "website", "relationship_type", "relationship_is_public",
            "internal_contact_name", "internal_contact_email", "internal_contact_phone",
            "internal_notes", "display_order", "is_featured", "is_published", "is_archived",
        )
        widgets = {
            "summary": forms.Textarea(attrs={"rows": 2}),
            "description": forms.Textarea(attrs={"rows": 5}),
            "history": forms.Textarea(attrs={"rows": 4}),
            "activities": forms.Textarea(attrs={"rows": 4, "placeholder": "Une activité par ligne"}),
            "internal_notes": forms.Textarea(attrs={"rows": 4}),
        }
        help_texts = {
            "relationship_type": "Statut interne de la relation NIVOX. Il ne constitue pas à lui seul un engagement contractuel.",
            "relationship_is_public": "Ne publiez ce statut que s’il est exact et validé pour cette entreprise.",
            "is_archived": "Une entreprise archivée ne sera pas affichée au public, même si elle est publiée.",
            "logo": "Image validée côté serveur, 8 Mo maximum.",
            "cover": "Image de présentation facultative, 8 Mo maximum.",
        }


class CompanyOfferForm(forms.ModelForm):
    class Meta:
        model = CompanyOffer
        fields = ("name", "kind", "category", "summary", "description", "commercial_details", "capacity", "unit", "display_order", "is_published")
        widgets = {"summary": forms.Textarea(attrs={"rows": 2}), "description": forms.Textarea(attrs={"rows": 4}), "commercial_details": forms.Textarea(attrs={"rows": 3})}


class CompanyMediaForm(forms.ModelForm):
    class Meta:
        model = CompanyMedia
        fields = ("title", "kind", "image", "image_alt", "video_file", "video_url", "display_order", "is_published")
        widgets = {"image_alt": forms.TextInput(attrs={"maxlength": "240"})}
        help_texts = {
            "image": "Photographie JPG, PNG, WebP ou GIF, 8 Mo maximum.",
            "video_file": "MP4 ou WebM validé côté serveur, 100 Mo maximum.",
            "video_url": "Lien HTTPS YouTube ou Vimeo. Utilisé uniquement pour un média vidéo.",
        }


class CommercialInquiryForm(forms.Form):
    full_name = forms.CharField(label="Nom et prénom", max_length=140, widget=forms.TextInput(attrs={"autocomplete": "name"}))
    organization = forms.CharField(label="Entreprise ou organisation", max_length=160, required=False, widget=forms.TextInput(attrs={"autocomplete": "organization"}))
    email = forms.EmailField(label="Adresse e-mail", max_length=254, widget=forms.EmailInput(attrs={"autocomplete": "email"}))
    phone = forms.CharField(label="Téléphone", max_length=32, required=False, widget=forms.TextInput(attrs={"type": "tel", "autocomplete": "tel"}))
    offer = forms.ModelChoiceField(label="Offre concernée", queryset=CompanyOffer.objects.none(), required=False, empty_label="Choisir une offre (facultatif)")
    product_or_service = forms.CharField(label="Produit ou service recherché", max_length=180)
    quantity = forms.CharField(label="Quantité ou volume souhaité", max_length=120, required=False)
    location = forms.CharField(label="Lieu de livraison ou d’intervention", max_length=180, required=False)
    message = forms.CharField(label="Informations complémentaires", max_length=5000, required=False, widget=forms.Textarea(attrs={"rows": 5}))
    privacy_consent = forms.BooleanField(label="J’accepte que NIVOX utilise ces informations pour traiter ma demande et me recontacter.", required=True)
    website = forms.CharField(required=False, widget=forms.TextInput(attrs={"tabindex": "-1", "autocomplete": "off"}))

    def __init__(self, *args, company=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.company = company
        if company:
            self.fields["offer"].queryset = company.offers.filter(is_published=True)
        else:
            self.fields["offer"].queryset = CompanyOffer.objects.filter(
                is_published=True, company__is_published=True, company__is_archived=False,
                company__sector__is_active=True,
            ).select_related("company")
        self.fields["offer"].label_from_instance = lambda offer: f"{offer.name} — {offer.company.name}"

    def clean_email(self):
        return self.cleaned_data["email"].strip().lower()

    def clean(self):
        cleaned = super().clean()
        offer = cleaned.get("offer")
        if offer and self.company and offer.company_id != self.company.pk:
            self.add_error("offer", "Choisissez une offre de l’entreprise concernée.")
        if offer and not self.company:
            company = offer.company
            if not company.is_published or company.is_archived or not company.sector.is_active:
                self.add_error("offer", "Cette offre n’est plus disponible.")
        return cleaned


class InquiryFilterForm(forms.Form):
    q = forms.CharField(required=False, label="Rechercher", widget=forms.TextInput(attrs={"type": "search", "placeholder": "Nom, e-mail, besoin ou entreprise"}))
    status = forms.ChoiceField(required=False, label="Statut", choices=(("", "Tous les statuts"), *CommercialInquiry.Status.choices))

    def filter_queryset(self, queryset):
        data = self.cleaned_data
        query = data.get("q", "").strip()[:100]
        if query:
            queryset = queryset.filter(
                Q(full_name__icontains=query) | Q(email__icontains=query)
                | Q(organization__icontains=query) | Q(product_or_service__icontains=query)
                | Q(company_name_snapshot__icontains=query)
            )
        if data.get("status"):
            queryset = queryset.filter(status=data["status"])
        return queryset


class InquiryUpdateForm(forms.ModelForm):
    note = forms.CharField(label="Ajouter une note à l’historique", required=False, max_length=4000, widget=forms.Textarea(attrs={"rows": 3}))

    class Meta:
        model = CommercialInquiry
        fields = ("status", "assigned_to", "internal_notes")
        widgets = {"internal_notes": forms.Textarea(attrs={"rows": 5})}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        from django.contrib.auth import get_user_model
        self.fields["assigned_to"].queryset = get_user_model().objects.filter(is_active=True, is_staff=True).order_by("first_name", "last_name", "username")
