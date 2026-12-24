from django import forms

from .models import Article


class ArticleForm(forms.ModelForm):
    class Meta:
        model = Article
        fields = (
            "title", "slug", "category", "excerpt", "body", "cover", "cover_alt",
            "is_featured", "is_published",
        )
        widgets = {
            "title": forms.TextInput(attrs={"placeholder": "Titre de l’actualité"}),
            "slug": forms.TextInput(attrs={"placeholder": "Généré automatiquement si laissé vide"}),
            "excerpt": forms.Textarea(attrs={"rows": 3, "maxlength": 320}),
            "body": forms.Textarea(attrs={"rows": 12}),
            "cover_alt": forms.TextInput(attrs={"placeholder": "Décrivez l’image pour les lecteurs d’écran"}),
        }

    def clean_cover(self):
        image = self.cleaned_data.get("cover")
        if image and image.size > 8 * 1024 * 1024:
            raise forms.ValidationError("L’image ne doit pas dépasser 8 Mo.")
        return image

    def clean(self):
        cleaned = super().clean()
        if cleaned.get("cover") and not cleaned.get("cover_alt", "").strip():
            self.add_error("cover_alt", "Ajoutez une description de cette image.")
        return cleaned
