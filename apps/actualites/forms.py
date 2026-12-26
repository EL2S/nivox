from django import forms

from .models import Article


class ArticleForm(forms.ModelForm):
    class Meta:
        model = Article
        fields = (
            "title", "slug", "category", "excerpt", "body", "media_type", "cover", "cover_alt",
            "video_file", "video_url", "is_featured", "is_published",
        )
        widgets = {
            "title": forms.TextInput(attrs={"placeholder": "Titre de l’actualité"}),
            "slug": forms.TextInput(attrs={"placeholder": "Généré automatiquement si laissé vide"}),
            "excerpt": forms.Textarea(attrs={"rows": 3, "maxlength": 320}),
            "body": forms.Textarea(attrs={"rows": 12}),
            "cover_alt": forms.TextInput(attrs={"placeholder": "Décrivez l’image pour les lecteurs d’écran"}),
            "video_url": forms.URLInput(attrs={"placeholder": "https://youtu.be/… ou https://vimeo.com/…"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["media_type"].help_text = "Choisissez un article avec image ou une vidéo à téléverser / intégrer depuis YouTube ou Vimeo."
        self.fields["cover"].help_text = "Image principale ou miniature facultative pour une vidéo. Taille maximale : 8 Mo."
        self.fields["video_file"].help_text = "Fichier MP4 ou WebM, 100 Mo maximum. Laissez vide si vous ajoutez un lien vidéo."
        self.fields["video_url"].help_text = "Lien HTTPS YouTube ou Vimeo. À utiliser à la place du fichier vidéo."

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
