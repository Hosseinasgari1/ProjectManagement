from django import template
from core.utils import to_jalali_str, format_rial

register = template.Library()


@register.filter
def to_jalali(value):
    return to_jalali_str(value, '%Y/%m/%d')


@register.filter
def to_jalali_dt(value):
    return to_jalali_str(value, '%Y/%m/%d - %H:%M')


@register.filter
def rial(value):
    return format_rial(value)


@register.filter
def get_item(dictionary, key):
    if isinstance(dictionary, dict):
        return dictionary.get(key)
    return None
