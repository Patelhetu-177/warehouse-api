"""Serializers for authentication, user administration, and warehouse workflows."""
from django.contrib.auth import get_user_model
from rest_framework import serializers
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer

from warehouse.models import DailyOccupancyHistory, Location, Pallet, Shuttle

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


class PalletSerializer(serializers.ModelSerializer):
    """Serializer for stored pallet details."""

    location_code = serializers.CharField(source="location.code", read_only=True)
    loaded_by_username = serializers.SerializerMethodField()

    class Meta:
        model = Pallet
        fields = (
            "id",
            "pallet_number",
            "barcode",
            "item_name",
            "quantity",
            "location_code",
            "loaded_at",
            "loaded_by_username",
        )

    def get_loaded_by_username(self, obj: Pallet):
        return obj.loaded_by.username if obj.loaded_by else None


class LocationSerializer(serializers.ModelSerializer):
    """Serializer for a 5x5 warehouse grid location and its current state."""

    state = serializers.SerializerMethodField()
    pallet = serializers.SerializerMethodField()

    class Meta:
        model = Location
        fields = ("code", "column", "row", "is_transfer_point", "state", "pallet")

    def get_state(self, obj: Location) -> str:
        if obj.is_transfer_point:
            return "transfer_point"
        return "occupied" if hasattr(obj, "pallet") and obj.pallet is not None else "free"

    def get_pallet(self, obj: Location):
        if hasattr(obj, "pallet") and obj.pallet is not None:
            return PalletSerializer(obj.pallet).data
        return None


class LoadPalletSerializer(serializers.Serializer):
    """Validation serializer for loading a pallet into a free storage location."""

    pallet_number = serializers.CharField(max_length=64)
    barcode = serializers.CharField(max_length=128)
    item_name = serializers.CharField(max_length=200)
    quantity = serializers.IntegerField(min_value=1)
    destination = serializers.CharField(max_length=4)

    def validate_pallet_number(self, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise serializers.ValidationError("Pallet number is required.")
        if Pallet.objects.filter(pallet_number=cleaned).exists():
            raise serializers.ValidationError(
                f"Pallet number '{cleaned}' is already in warehouse stock."
            )
        return cleaned

    def validate_barcode(self, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise serializers.ValidationError("Barcode is required.")
        if Pallet.objects.filter(barcode=cleaned).exists():
            raise serializers.ValidationError(
                f"Barcode '{cleaned}' is already in warehouse stock."
            )
        return cleaned

    def validate_item_name(self, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise serializers.ValidationError("Item/product name is required.")
        return cleaned

    def validate_destination(self, value: str) -> str:
        return value.strip().upper()


class UnloadPalletSerializer(serializers.Serializer):
    """Validation serializer for unloading a pallet from a storage location."""

    location = serializers.CharField(max_length=4)

    def validate_location(self, value: str) -> str:
        return value.strip().upper()


class ShuttleSerializer(serializers.ModelSerializer):
    """Serializer for the warehouse shuttle status."""

    class Meta:
        model = Shuttle
        fields = ("identifier", "status", "battery_percentage", "updated_at")


class DailyOccupancyHistorySerializer(serializers.ModelSerializer):
    """Serializer for 7-day daily occupancy history."""

    class Meta:
        model = DailyOccupancyHistory
        fields = ("date", "occupied_count", "free_count", "note")
