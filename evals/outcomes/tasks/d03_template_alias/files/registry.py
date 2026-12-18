from template import Template


class Registry:
    def __init__(self):
        self._templates = {}

    def register(self, template: Template):
        if template.name in self._templates:
            raise KeyError(f"duplicate template {template.name!r}")
        self._templates[template.name] = template

    def get(self, name) -> Template:
        return self._templates[name]

    def names(self):
        return sorted(self._templates)
