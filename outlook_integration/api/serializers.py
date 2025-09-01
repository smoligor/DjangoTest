from __future__ import annotations

from rest_framework import serializers

from ..models import MailboxAccount


class MailboxAccountSerializer(serializers.ModelSerializer):
    class Meta:
        model = MailboxAccount
        fields = ("email", "display_name", "last_synced_inbox_at", "last_synced_sent_at")


class MessagesCountersSerializer(serializers.Serializer):
    inbox = serializers.IntegerField()
    sent = serializers.IntegerField()


class StatusResponseSerializer(serializers.Serializer):
    status = serializers.CharField()
    account = MailboxAccountSerializer(allow_null=True)
    messages = MessagesCountersSerializer()


class OAuthCallbackResponseSerializer(serializers.Serializer):
    status = serializers.CharField()
    ms_user_id = serializers.CharField()
    email = serializers.EmailField()
    display_name = serializers.CharField(allow_blank=True)

