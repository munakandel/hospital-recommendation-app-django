import os

from django.contrib.auth.models import User
from django.core.management.base import BaseCommand


class Command(BaseCommand):
    help = "Create or update the public demo account from DEMO_USERNAME / DEMO_PASSWORD."

    def handle(self, *args, **opts):
        username = os.environ.get("DEMO_USERNAME")
        password = os.environ.get("DEMO_PASSWORD")
        if not username or not password:
            self.stdout.write("DEMO_USERNAME / DEMO_PASSWORD not set; skipping demo user.")
            return
        user, created = User.objects.get_or_create(username=username, defaults={"email": ""})
        user.set_password(password)
        user.is_staff = False
        user.is_superuser = False
        user.save()
        self.stdout.write(f"Demo user '{username}' {'created' if created else 'updated'}.")
