"""Fields that take JSON types as they are. DRF's own turn "5" into 5 and "yes" into true."""

import re
from datetime import UTC

from rest_framework import serializers


class UTCDateTimeField(serializers.DateTimeField):
    """`2026-12-13T10:20:00Z`"""

    def __init__(self, **kwargs):
        super().__init__(format='%Y-%m-%dT%H:%M:%SZ', default_timezone=UTC, **kwargs)


class IntField(serializers.IntegerField):
    def to_internal_value(self, data):
        if isinstance(data, bool) or not isinstance(data, int):
            self.fail('invalid')
        return data


class BoolField(serializers.BooleanField):
    def to_internal_value(self, data):
        if not isinstance(data, bool):
            self.fail('invalid', input=data)
        return data


class TextField(serializers.CharField):
    def to_internal_value(self, data):
        if not isinstance(data, str):
            self.fail('invalid')
        return super().to_internal_value(data)


class DayField(serializers.DateField):
    def to_internal_value(self, data):
        if not isinstance(data, str) or not re.fullmatch(r'[0-9]{4}-[0-9]{2}-[0-9]{2}', data):
            self.fail('invalid', format='YYYY-MM-DD')
        return super().to_internal_value(data)


class InputSerializer(serializers.Serializer):
    """Request body; unknown fields are errors, so typos do not pass silently."""

    def to_internal_value(self, data):
        values = super().to_internal_value(data)
        unknown = sorted(set(data) - set(self.fields))
        if unknown:
            raise serializers.ValidationError({'non_field_errors': [f'unknown field(s): {", ".join(unknown)}']})
        return values


class MoveInput(InputSerializer):
    parent_id = IntField(allow_null=True)
    position = IntField(min_value=0)
