"""Check field names against the model metadata actually delivered with a view."""
import xml.etree.ElementTree as ET


SUBVIEWS = {'form', 'list', 'kanban', 'graph', 'calendar', 'pivot'}


def validate_architecture(model, architecture, models):
    missing = []
    checked = 0

    def visit(node, current_model):
        nonlocal checked
        related_model = None
        if node.tag == 'field' and node.get('name'):
            name = node.get('name')
            metadata = models.get(current_model, {}).get('fields', {})
            field = metadata.get(name)
            checked += 1
            if field is None:
                missing.append(f'{current_model}.{name}')
            else:
                related_model = field.get('relation')
        for child in node:
            if node.tag == 'field' and child.tag in SUBVIEWS:
                if not related_model:
                    missing.append(f'{current_model}.{node.get("name")}: missing subview relation')
                    continue
                visit(child, related_model)
            else:
                visit(child, current_model)

    visit(ET.fromstring(architecture), model)
    if missing:
        raise AssertionError('Undefined view fields: ' + ', '.join(sorted(set(missing))))
    return checked
