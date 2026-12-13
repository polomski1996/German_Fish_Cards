"""Własne ikony WhiteRabbit (SVG, kanciasty styl jak logo). Kolor dziedziczą z tekstu.

Użycie w szablonie:  {% load ui_icons %} ... {% icon "edit" %}  lub  {% icon "timer" "icon--lg" %}
"""
from django import template
from django.utils.html import format_html, mark_safe

register = template.Library()

ICONS = {
    "edit": '<path d="M4 20l1-5L15.5 4.5l4 4L9 19z"/><path d="M13 7l4 4"/><path d="M4 20h7"/>',
    "trash": '<path d="M4 6h16"/><path d="M9 6V3h6v3"/><path d="M6 6l1.2 15h9.6L18 6"/><path d="M10 10v7"/><path d="M14 10v7"/>',
    "offline": '<path d="M3 10.5l9-5.5 9 5.5"/><path d="M7 14.5l5-3 5 3"/><path d="M12 19v.5"/><path d="M4 4l16 16"/>',
    "celebrate": '<path d="M3 21l4.5-12 7.5 7.5z"/><path d="M14 3v3"/><path d="M19 5l-2 2"/><path d="M21 10h-3"/><path d="M11 8l2-2"/><path d="M17 14l2 0.5"/>',
    "timer": '<path d="M9 2h6"/><path d="M12 2v3"/><path d="M8.5 6.5h7l4 4v5l-4 4h-7l-4-4v-5z"/><path d="M12 9.5v3.5l2.5 1.5"/>',
    "check": '<path d="M4 12.5l5 5L20 6.5"/>',
    "cross": '<path d="M5 5l14 14"/><path d="M19 5L5 19"/>',
    "back": '<path d="M20 12H5"/><path d="M11 5l-7 7 7 7"/>',
    "restore": '<path d="M4 4v5h5"/><path d="M5 9l4-4h6l4 4v6l-4 4H9l-4-4"/>',
    "chevron-right": '<path d="M9 5l7 7-7 7"/>',
    "chevron-down": '<path d="M5 9l7 7 7-7"/>',
}


@register.simple_tag
def icon(name, extra_class=""):
    paths = ICONS[name]
    cls = f"icon icon--{name} {extra_class}".strip()
    return format_html(
        '<svg class="{}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" '
        'stroke-linecap="square" stroke-linejoin="miter" aria-hidden="true" focusable="false">{}</svg>',
        cls,
        mark_safe(paths),
    )
