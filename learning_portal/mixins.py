class DataMixin:
    title_page = ""
    paginate_by = None

    def get_mixin_context(self):
        return {"title_page": self.title_page}

    def get_context_data(self, **kwargs):
        return super().get_context_data(**{**self.get_mixin_context(), **kwargs})
