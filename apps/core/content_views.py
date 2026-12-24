from apps.core.audit import record_activity
from django.contrib.auth.mixins import LoginRequiredMixin, UserPassesTestMixin
from django.urls import reverse
from django.views.generic import CreateView, DeleteView, ListView, UpdateView


class PanelStaffMixin(LoginRequiredMixin, UserPassesTestMixin):
    login_url = "core:panel_login"

    def test_func(self):
        user = self.request.user
        return user.is_active and user.is_staff and (
            user.is_superuser or user.has_perm("portfolio.view_project") or user.has_perm("actualites.view_article")
        )


class PanelContentPermissionMixin(PanelStaffMixin):
    permission_required = ""
    resource_singular = "contenu"

    def form_valid(self, form):
        creating = getattr(self, "object", None) is None
        was_published = getattr(self.object, "is_published", None) if not creating else None
        response = super().form_valid(form)
        action = "content.created" if creating else "content.updated"
        record_activity(self.request, action, f"{self.resource_singular.title()} {'créé' if creating else 'modifié'} : {self.object}", self.object)
        if not creating and was_published != self.object.is_published:
            publication_action = "content.published" if self.object.is_published else "content.unpublished"
            record_activity(self.request, publication_action, f"{self.resource_singular.title()} {'publié' if self.object.is_published else 'dépublié'} : {self.object}", self.object)
        return response

    def delete(self, request, *args, **kwargs):
        self.object = self.get_object()
        record_activity(request, "content.deleted", f"{self.resource_singular.title()} supprimé : {self.object}", self.object)
        return super().delete(request, *args, **kwargs)

    def test_func(self):
        user = self.request.user
        return user.is_active and user.is_staff and (user.is_superuser or user.has_perm(self.permission_required))


class PanelContentListView(PanelContentPermissionMixin, ListView):
    template_name = "core/content_list.html"
    context_object_name = "items"
    paginate_by = 20
    resource_label = "Contenus"
    active_content = ""
    permission_required = ""
    list_url_name = ""
    create_url_name = ""
    edit_url_name = ""
    delete_url_name = ""

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context.update({"resource_label": self.resource_label, "active_content": self.active_content, "create_url": reverse(self.create_url_name), "edit_url_name": self.edit_url_name, "delete_url_name": self.delete_url_name, "list_url": reverse(self.list_url_name), "can_add_content": self.request.user.is_superuser or self.request.user.has_perm(self.model._meta.app_label + ".add_" + self.model._meta.model_name), "can_change_content": self.request.user.is_superuser or self.request.user.has_perm(self.model._meta.app_label + ".change_" + self.model._meta.model_name), "can_delete_content": self.request.user.is_superuser or self.request.user.has_perm(self.model._meta.app_label + ".delete_" + self.model._meta.model_name)})
        return context


class PanelContentCreateView(PanelContentPermissionMixin, CreateView):
    template_name = "core/content_form.html"
    resource_label = "Contenu"
    active_content = ""
    permission_required = ""
    list_url_name = ""
    form_help = ""

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context.update({"resource_label": self.resource_label, "active_content": self.active_content, "list_url": reverse(self.list_url_name), "form_help": self.form_help, "page_action": "Ajouter"})
        return context


class PanelContentUpdateView(PanelContentPermissionMixin, UpdateView):
    template_name = "core/content_form.html"
    resource_label = "Contenu"
    active_content = ""
    permission_required = ""
    list_url_name = ""
    form_help = ""

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context.update({"resource_label": self.resource_label, "active_content": self.active_content, "list_url": reverse(self.list_url_name), "form_help": self.form_help, "page_action": "Modifier"})
        return context


class PanelContentDeleteView(PanelContentPermissionMixin, DeleteView):
    template_name = "core/content_confirm_delete.html"
    resource_label = "Contenu"
    active_content = ""
    permission_required = ""
    list_url_name = ""

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context.update({"resource_label": self.resource_label, "active_content": self.active_content, "list_url": reverse(self.list_url_name)})
        return context
