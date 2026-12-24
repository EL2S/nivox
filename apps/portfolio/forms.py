from django import forms

from .models import Project


MAX_IMAGE_SIZE = 8 * 1024 * 1024


class ProjectForm(forms.ModelForm):
    class Meta:
        model = Project
        fields = (
            "title", "slug", "client_name", "category", "expertise", "excerpt",
            "description", "cover", "cover_alt", "media_type", "video_file", "video_url",
            "display_order", "project_url", "is_featured", "is_published",
        )
        widgets = {
            "title": forms.TextInput(attrs={"placeholder": "Ex. Refonte du site de…"}),
            "slug": forms.TextInput(attrs={"placeholder": "Généré automatiquement si laissé vide"}),
            "expertise": forms.TextInput(attrs={"placeholder": "Site vitrine, identité visuelle…"}),
            "excerpt": forms.Textarea(attrs={"rows": 3, "maxlength": 320}),
            "description": forms.Textarea(attrs={"rows": 9}),
            "cover_alt": forms.TextInput(attrs={"placeholder": "Décrivez l’image pour les lecteurs d’écran"}),
            "project_url": forms.URLInput(attrs={"placeholder": "https://…"}),
            "video_url": forms.URLInput(attrs={"placeholder": "https://youtu.be/… ou https://vimeo.com/…"}),
            "display_order": forms.NumberInput(attrs={"min": "0", "step": "1"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["cover"].help_text = "Image de couverture ou miniature affichée dans le téléphone. Taille maximale : 8 Mo."
        self.fields["media_type"].help_text = "Choisissez Affiche / flyer pour un visuel, ou Vidéo pour ajouter un fichier MP4/WebM ou un lien YouTube/Vimeo."
        self.fields["video_file"].help_text = "MP4 ou WebM, 100 Mo maximum. Laissez vide si vous renseignez un lien vidéo."
        self.fields["video_url"].help_text = "Optionnel si un fichier vidéo est ajouté. Seuls YouTube et Vimeo sont acceptés."

    def clean_cover(self):
        image = self.cleaned_data.get("cover")
        if image and image.size > MAX_IMAGE_SIZE:
            raise forms.ValidationError("L’image ne doit pas dépasser 8 Mo.")
        return image
