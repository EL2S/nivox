import re
from urllib.parse import parse_qs, urlsplit

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import FileExtensionValidator
from django.db import models
from django.utils import timezone
from PIL import Image, UnidentifiedImageError

from apps.core.models import unique_slug


MAX_IMAGE_BYTES = 8 * 1024 * 1024
MAX_VIDEO_BYTES = 100 * 1024 * 1024


def validate_image_size(file_obj):
    if file_obj.size > MAX_IMAGE_BYTES:
        raise ValidationError("L’image ne doit pas dépasser 8 Mo.")


def validate_image_content(file_obj):
    """Reject files that only claim to be images by filename or content type."""
    stream = getattr(file_obj, "file", file_obj)
    try:
        position = stream.tell()
        stream.seek(0)
        with Image.open(stream) as image:
            image.verify()
        stream.seek(position)
    except (UnidentifiedImageError, OSError, ValueError, AttributeError):
        raise ValidationError("Le fichier envoyé n’est pas une image valide.")


def validate_video_signature(file_obj):
    name = (getattr(file_obj, "name", "") or "").lower()
    if not name.endswith((".mp4", ".webm")):
        raise ValidationError("Formats vidéo acceptés : MP4 et WebM.")
    if file_obj.size > MAX_VIDEO_BYTES:
        raise ValidationError("La vidéo ne doit pas dépasser 100 Mo.")
    stream = getattr(file_obj, "file", file_obj)
    try:
        position = stream.tell()
        stream.seek(0)
        signature = stream.read(16)
        stream.seek(position)
    except (AttributeError, OSError, ValueError):
        raise ValidationError("Le fichier vidéo ne peut pas être lu.")
    valid_mp4 = name.endswith(".mp4") and signature[4:8] == b"ftyp"
    valid_webm = name.endswith(".webm") and signature.startswith(b"\x1a\x45\xdf\xa3")
    if not (valid_mp4 or valid_webm):
        raise ValidationError("Le contenu du fichier ne correspond pas à une vidéo MP4 ou WebM valide.")


def safe_video_embed_url(url):
    parsed = urlsplit((url or "").strip())
    host = (parsed.hostname or "").lower().removeprefix("www.")
    parts = [part for part in parsed.path.split("/") if part]
    video_id = ""
    if parsed.scheme != "https":
        return ""
    if host == "youtu.be":
        video_id = parts[0] if parts else ""
    elif host == "youtube.com" or host.endswith(".youtube.com"):
        video_id = parse_qs(parsed.query).get("v", [""])[0]
        if not video_id and len(parts) > 1 and parts[0] in {"embed", "shorts", "live"}:
            video_id = parts[1]
    elif host == "vimeo.com" or host.endswith(".vimeo.com"):
        video_id = next((part for part in reversed(parts) if part.isdigit()), "")
        if video_id:
            return f"https://player.vimeo.com/video/{video_id}"
    else:
        return ""
    if re.fullmatch(r"[A-Za-z0-9_-]{11}", video_id or ""):
        return f"https://www.youtube-nocookie.com/embed/{video_id}"
    return ""


class Sector(models.Model):
    name = models.CharField("nom du secteur", max_length=100, unique=True)
    slug = models.SlugField("adresse", max_length=120, unique=True, blank=True)
    description = models.CharField("description", max_length=240, blank=True)
    display_order = models.PositiveSmallIntegerField("ordre", default=0)
    is_active = models.BooleanField("actif", default=True)
    created_at = models.DateTimeField("créé le", auto_now_add=True)
    updated_at = models.DateTimeField("modifié le", auto_now=True)

    class Meta:
        ordering = ["display_order", "name"]
        verbose_name = "secteur d’activité"
        verbose_name_plural = "secteurs d’activité"

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = unique_slug(self, self.name)
        super().save(*args, **kwargs)

    def __str__(self):
        return self.name


class Company(models.Model):
    class RelationshipType(models.TextChoices):
        NONE = "none", "Aucun statut commercial déclaré"
        PARTNER = "partner", "Entreprise partenaire"
        REPRESENTED = "represented", "Entreprise représentée"
        SUPPLIER = "supplier", "Fournisseur référencé"
        SERVICE_PROVIDER = "service_provider", "Prestataire partenaire"

    name = models.CharField("nom de l’entreprise", max_length=180)
    slug = models.SlugField("adresse de la fiche", max_length=220, unique=True, blank=True)
    sector = models.ForeignKey(Sector, on_delete=models.PROTECT, related_name="companies", verbose_name="secteur")
    summary = models.CharField("présentation courte", max_length=320)
    description = models.TextField("présentation générale")
    history = models.TextField("histoire et profil", blank=True)
    activities = models.TextField("activités", blank=True, help_text="Une activité par ligne.")
    logo = models.ImageField("logo", upload_to="network/logos/%Y/%m/", blank=True, validators=[validate_image_size, validate_image_content])
    cover = models.ImageField("image de présentation", upload_to="network/covers/%Y/%m/", blank=True, validators=[validate_image_size, validate_image_content])
    cover_alt = models.CharField("description de l’image", max_length=240, blank=True)
    city = models.CharField("ville", max_length=100, blank=True)
    country = models.CharField("pays", max_length=100, blank=True)
    public_email = models.EmailField("e-mail public", max_length=254, blank=True)
    public_phone = models.CharField("téléphone public", max_length=32, blank=True)
    website = models.URLField("site web", max_length=500, blank=True)
    relationship_type = models.CharField("relation commerciale interne", max_length=24, choices=RelationshipType.choices, default=RelationshipType.NONE)
    relationship_is_public = models.BooleanField("afficher le statut relationnel au public", default=False)
    internal_contact_name = models.CharField("contact interne", max_length=120, blank=True)
    internal_contact_email = models.EmailField("e-mail interne", max_length=254, blank=True)
    internal_contact_phone = models.CharField("téléphone interne", max_length=32, blank=True)
    internal_notes = models.TextField("notes internes", blank=True)
    display_order = models.PositiveSmallIntegerField("ordre d’affichage", default=0)
    is_featured = models.BooleanField("mettre en avant sur l’accueil", default=False)
    is_published = models.BooleanField("publiée", default=False)
    is_archived = models.BooleanField("archivée", default=False)
    published_at = models.DateTimeField("publiée le", null=True, blank=True)
    created_at = models.DateTimeField("créée le", auto_now_add=True)
    updated_at = models.DateTimeField("modifiée le", auto_now=True)

    class Meta:
        ordering = ["display_order", "name"]
        indexes = [
            models.Index(fields=["is_published", "is_archived", "published_at"], name="company_public_idx"),
            models.Index(fields=["sector", "display_order"], name="company_sector_order_idx"),
        ]
        permissions = [("manage_network", "Peut gérer le réseau professionnel")]
        verbose_name = "entreprise du réseau"
        verbose_name_plural = "entreprises du réseau"

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = unique_slug(self, self.name)
        if self.is_published and self.published_at is None:
            self.published_at = timezone.now()
        super().save(*args, **kwargs)

    def __str__(self):
        return self.name

    @property
    def activity_items(self):
        return [line.strip() for line in self.activities.splitlines() if line.strip()]

    @property
    def location(self):
        return " · ".join(value for value in (self.city, self.country) if value)


class CompanyOffer(models.Model):
    class Kind(models.TextChoices):
        PRODUCT = "product", "Produit"
        SERVICE = "service", "Service"
        CAPACITY = "capacity", "Capacité commerciale"
        REFERENCE = "reference", "Réalisation ou référence"

    company = models.ForeignKey(Company, on_delete=models.CASCADE, related_name="offers", verbose_name="entreprise")
    name = models.CharField("nom de l’offre", max_length=180)
    kind = models.CharField("type", max_length=16, choices=Kind.choices, default=Kind.PRODUCT)
    category = models.CharField("catégorie", max_length=100, blank=True)
    summary = models.CharField("résumé", max_length=320, blank=True)
    description = models.TextField("description", blank=True)
    commercial_details = models.TextField("informations commerciales publiques", blank=True)
    capacity = models.CharField("quantité ou capacité", max_length=120, blank=True)
    unit = models.CharField("unité", max_length=60, blank=True)
    display_order = models.PositiveSmallIntegerField("ordre", default=0)
    is_published = models.BooleanField("publiée", default=False)
    created_at = models.DateTimeField("créée le", auto_now_add=True)
    updated_at = models.DateTimeField("modifiée le", auto_now=True)

    class Meta:
        ordering = ["display_order", "name"]
        indexes = [models.Index(fields=["company", "is_published", "display_order"], name="offer_company_pub_idx")]
        verbose_name = "offre d’entreprise"
        verbose_name_plural = "offres d’entreprise"

    def __str__(self):
        return f"{self.name} — {self.company.name}"


class CompanyMedia(models.Model):
    class Kind(models.TextChoices):
        IMAGE = "image", "Photographie"
        VIDEO = "video", "Vidéo"

    company = models.ForeignKey(Company, on_delete=models.CASCADE, related_name="media", verbose_name="entreprise")
    title = models.CharField("titre", max_length=180)
    kind = models.CharField("type de média", max_length=8, choices=Kind.choices, default=Kind.IMAGE)
    image = models.ImageField("photographie", upload_to="network/gallery/%Y/%m/", blank=True, validators=[validate_image_size, validate_image_content])
    image_alt = models.CharField("description de l’image", max_length=240, blank=True)
    video_file = models.FileField("fichier vidéo", upload_to="network/videos/%Y/%m/", blank=True, validators=[FileExtensionValidator(["mp4", "webm"]), validate_video_signature])
    video_url = models.URLField("lien YouTube ou Vimeo", max_length=500, blank=True)
    display_order = models.PositiveSmallIntegerField("ordre", default=0)
    is_published = models.BooleanField("publié", default=False)
    created_at = models.DateTimeField("créé le", auto_now_add=True)

    class Meta:
        ordering = ["display_order", "pk"]
        verbose_name = "média d’entreprise"
        verbose_name_plural = "médias d’entreprise"

    def clean(self):
        super().clean()
        if self.kind == self.Kind.IMAGE:
            if not self.image:
                raise ValidationError({"image": "Ajoutez une photographie pour ce média."})
            if self.video_file or self.video_url:
                raise ValidationError("Retirez les champs vidéo pour une photographie.")
        else:
            if bool(self.video_file) == bool(self.video_url):
                raise ValidationError("Ajoutez un fichier vidéo ou un lien YouTube/Vimeo, mais pas les deux.")
            if self.image:
                raise ValidationError({"image": "Retirez la photographie pour un média vidéo."})
            if self.video_url and not safe_video_embed_url(self.video_url):
                raise ValidationError({"video_url": "Utilisez un lien HTTPS valide de YouTube ou Vimeo."})

    @property
    def video_embed_url(self):
        return safe_video_embed_url(self.video_url)

    def __str__(self):
        return f"{self.title} — {self.company.name}"


class CommercialInquiry(models.Model):
    class Status(models.TextChoices):
        NEW = "new", "Nouvelle"
        QUALIFYING = "qualifying", "À qualifier"
        CONTACTING = "contacting", "Prise de contact"
        PROPOSAL = "proposal", "Proposition transmise"
        WON = "won", "Aboutie"
        LOST = "lost", "Sans suite"
        CLOSED = "closed", "Clôturée"

    full_name = models.CharField("nom et prénom", max_length=140)
    organization = models.CharField("entreprise du demandeur", max_length=160, blank=True)
    email = models.EmailField("adresse e-mail", max_length=254)
    phone = models.CharField("téléphone", max_length=32, blank=True)
    company = models.ForeignKey(Company, on_delete=models.SET_NULL, null=True, blank=True, related_name="inquiries", verbose_name="entreprise concernée")
    company_name_snapshot = models.CharField("entreprise concernée à la réception", max_length=180, blank=True)
    offer = models.ForeignKey(CompanyOffer, on_delete=models.SET_NULL, null=True, blank=True, related_name="inquiries", verbose_name="offre concernée")
    product_or_service = models.CharField("produit ou service recherché", max_length=180)
    quantity = models.CharField("quantité ou volume", max_length=120, blank=True)
    location = models.CharField("lieu de livraison ou d’intervention", max_length=180, blank=True)
    message = models.TextField("informations complémentaires", max_length=5000, blank=True)
    privacy_consent = models.BooleanField("accord de traitement", default=False)
    consented_at = models.DateTimeField("accord donné le", null=True, blank=True)
    status = models.CharField("statut", max_length=16, choices=Status.choices, default=Status.NEW, db_index=True)
    assigned_to = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="network_inquiries", verbose_name="responsable NIVOX")
    internal_notes = models.TextField("notes internes", blank=True)
    created_at = models.DateTimeField("reçue le", auto_now_add=True, db_index=True)
    updated_at = models.DateTimeField("modifiée le", auto_now=True)

    class Meta:
        ordering = ["-created_at", "-pk"]
        indexes = [models.Index(fields=["status", "created_at"], name="inquiry_status_date_idx")]
        permissions = [("manage_commercial_inquiries", "Peut gérer les demandes commerciales du réseau")]
        verbose_name = "demande commerciale"
        verbose_name_plural = "demandes commerciales"

    def save(self, *args, **kwargs):
        self.email = (self.email or "").strip().lower()
        if self.company and not self.company_name_snapshot:
            self.company_name_snapshot = self.company.name
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.full_name} — {self.company_name_snapshot or 'Réseau NIVOX'}"


class CommercialInquiryEvent(models.Model):
    inquiry = models.ForeignKey(CommercialInquiry, on_delete=models.CASCADE, related_name="events", verbose_name="demande")
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="network_inquiry_events", verbose_name="auteur")
    previous_status = models.CharField("ancien statut", max_length=16, choices=CommercialInquiry.Status.choices, blank=True)
    new_status = models.CharField("nouveau statut", max_length=16, choices=CommercialInquiry.Status.choices, blank=True)
    note = models.TextField("note interne", blank=True)
    created_at = models.DateTimeField("date et heure", auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-pk"]
        verbose_name = "événement de demande commerciale"
        verbose_name_plural = "historique des demandes commerciales"

    def __str__(self):
        return f"Suivi de la demande #{self.inquiry_id} — {self.created_at:%Y-%m-%d %H:%M}"
