"""Serializers for authentication and user administration."""
from django.contrib.auth import get_user_model
from rest_framework import serializers
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer

User = get_user_model()


class UserSerializer(serializers.ModelSerializer):
    """Public representation of a warehouse user."""

    class Meta:
        model = User
        fields = ("id", "username", "email", "role", "is_active", "date_joined")
        read_only_fields = ("id", "username", "date_joined")


class LoginTokenObtainPairSerializer(TokenObtainPairSerializer):
    """JWT login serializer that also returns user profile details."""

    def validate(self, attrs):
        data = super().validate(attrs)
        data["user"] = UserSerializer(self.user).data
        return data


class CreateUserSerializer(serializers.ModelSerializer):
    """Admin serializer to create a user with an initial password and role."""

    password = serializers.CharField(write_only=True, min_length=8, max_length=128)

    class Meta:
        model = User
        fields = ("id", "username", "email", "password", "role", "is_active")
        read_only_fields = ("id",)

    def validate_username(self, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise serializers.ValidationError("Username cannot be blank.")
        if User.objects.filter(username=cleaned).exists():
            raise serializers.ValidationError("A user with this username already exists.")
        return cleaned

    def validate_password(self, value: str) -> str:
        if any(ch.isspace() for ch in value):
            raise serializers.ValidationError("Password must not contain whitespace.")
        return value

    def create(self, validated_data):
        password = validated_data.pop("password")
        user = User(**validated_data)
        user.set_password(password)
        user.save()
        return user


class UpdateUserSerializer(serializers.ModelSerializer):
    """Admin serializer to update role, email, or active status."""

    class Meta:
        model = User
        fields = ("role", "email", "is_active")


class ResetPasswordSerializer(serializers.Serializer):
    """Admin serializer to set or reset a user's password."""

    password = serializers.CharField(write_only=True, min_length=8, max_length=128)

    def validate_password(self, value: str) -> str:
        if any(ch.isspace() for ch in value):
            raise serializers.ValidationError("Password must not contain whitespace.")
        return value
