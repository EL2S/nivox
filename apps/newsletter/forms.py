from django import forms


class NewsletterSubscriptionForm(forms.Form):
    email = forms.EmailField(
        label="Votre adresse e-mail",
        max_length=254,
        widget=forms.EmailInput(attrs={
            "id": "id_newsletter_email",
            "autocomplete": "email",
            "placeholder": "Votre adresse e-mail",
            "maxlength": "254",
        }),
    )
    consent = forms.BooleanField(
        label="J’accepte de recevoir les actualités NIVOX par e-mail. Je peux me désabonner à tout moment.",
        required=True,
        error_messages={"required": "Veuillez confirmer votre inscription à la newsletter."},
    )
    website = forms.CharField(required=False, widget=forms.TextInput(attrs={"tabindex": "-1", "autocomplete": "off"}))

    def clean_email(self):
        return self.cleaned_data["email"].strip().lower()
