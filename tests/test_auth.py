"""Authentication: registration, login, profile access."""
import pytest
from django.contrib.auth import get_user_model
from django.urls import reverse

from accounts.forms import RegistrationForm
from tests.factories import UserFactory

User = get_user_model()
pytestmark = pytest.mark.django_db


class TestRegistrationForm:
    def test_valid(self):
        form = RegistrationForm(data={
            "username": "newbie", "email": "newbie@example.com",
            "password1": "Sup3rStrongPwd!", "password2": "Sup3rStrongPwd!"})
        assert form.is_valid(), form.errors

    def test_duplicate_email_rejected(self):
        UserFactory(email="taken@example.com")
        form = RegistrationForm(data={
            "username": "another", "email": "TAKEN@example.com",
            "password1": "Sup3rStrongPwd!", "password2": "Sup3rStrongPwd!"})
        assert not form.is_valid() and "email" in form.errors


class TestRegistrationView:
    def test_register_creates_and_logs_in(self, client):
        response = client.post(reverse("accounts:register"), {
            "username": "fresh", "email": "fresh@example.com",
            "password1": "Sup3rStrongPwd!", "password2": "Sup3rStrongPwd!"})
        assert response.status_code == 302
        assert User.objects.filter(username="fresh").exists()
        assert "_auth_user_id" in client.session


class TestLogin:
    def test_login_succeeds(self, client, user):
        response = client.post(reverse("accounts:login"),
                               {"username": user.username, "password": "pass12345"})
        assert response.status_code == 302 and "_auth_user_id" in client.session

    def test_login_wrong_password_fails(self, client, user):
        response = client.post(reverse("accounts:login"),
                               {"username": user.username, "password": "wrong"})
        assert response.status_code == 200 and "_auth_user_id" not in client.session


class TestProfileAccess:
    def test_own_profile_requires_login(self, client):
        response = client.get(reverse("accounts:profile"))
        assert response.status_code == 302 and "/login/" in response["Location"]

    def test_public_profile_visible_to_anonymous(self, client, user):
        response = client.get(
            reverse("accounts:public-profile", kwargs={"username": user.username}))
        assert response.status_code == 200
