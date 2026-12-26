from datetime import date
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.management.base import BaseCommand
from django.db import transaction

from accounts.models import InternshipRequest, StudentProfile

User = get_user_model()


class Command(BaseCommand):
    help = "Seed realistic accounts, StudentProfile records, and InternshipRequest rows for Lab 07."

    @transaction.atomic
    def handle(self, *args, **options):
        student_group, _ = Group.objects.get_or_create(name="Student")
        lecturer_group, _ = Group.objects.get_or_create(name="Lecturer")

        # 1. Lecturer accounts
        lecturer, created = User.objects.get_or_create(
            username="dr_novak",
            defaults={
                "email": "novak@university.edu",
                "first_name": "Petr",
                "last_name": "Novak",
                "faculty": "Faculty of Informatics",
                "is_staff": True,
            },
        )
        if created:
            lecturer.set_password("Pokus123")
            lecturer.save()
        lecturer.groups.add(lecturer_group)

        # 2. Students + StudentProfile records
        students_spec = [
            {
                "username": "student1",
                "email": "student1@university.edu",
                "first_name": "Anna",
                "last_name": "Kralova",
                "student_id": "STU001",
                "faculty": "Faculty of Informatics",
                "gpa": Decimal("3.85"),
                "major": "Software Engineering",
            },
            {
                "username": "student2",
                "email": "student2@university.edu",
                "first_name": "Tomas",
                "last_name": "Dvorak",
                "student_id": "STU002",
                "faculty": "Faculty of Informatics",
                "gpa": Decimal("3.20"),
                "major": "Data Science",
            },
            {
                "username": "student3",
                "email": "student3@university.edu",
                "first_name": "Eva",
                "last_name": "Horakova",
                "student_id": "STU003",
                "faculty": "Faculty of Engineering",
                "gpa": Decimal("2.45"),
                "major": "Embedded Systems",
            },
        ]

        users_by_username = {}
        for spec in students_spec:
            user, created = User.objects.get_or_create(
                username=spec["username"],
                defaults={
                    "email": spec["email"],
                    "first_name": spec["first_name"],
                    "last_name": spec["last_name"],
                    "student_id": spec["student_id"],
                    "faculty": spec["faculty"],
                },
            )
            if created:
                user.set_password("Pokus123")
                user.save()
            user.groups.add(student_group)

            StudentProfile.objects.update_or_create(
                user=user,
                defaults={
                    "student_id": spec["student_id"],
                    "gpa": spec["gpa"],
                    "major": spec["major"],
                },
            )
            users_by_username[spec["username"]] = user

        # 3. Internship requests (TitleCase statuses matching accounts views/models)
        requests_spec = [
            {
                "student": users_by_username["student1"],
                "company_name": "TechCorp",
                "position": "Backend Developer Intern",
                "start_date": date(2027, 6, 1),
                "end_date": date(2027, 8, 31),
                "status": "Approved",
            },
            {
                "student": users_by_username["student1"],
                "company_name": "CloudScale",
                "position": "Platform Engineering Intern",
                "start_date": date(2027, 7, 1),
                "end_date": date(2027, 9, 15),
                "status": "Pending",
            },
            {
                "student": users_by_username["student2"],
                "company_name": "DataPulse",
                "position": "ML Analyst Intern",
                "start_date": date(2027, 6, 15),
                "end_date": date(2027, 8, 20),
                "status": "Approved",
            },
            {
                "student": users_by_username["student3"],
                "company_name": "HardwareWorks",
                "position": "Firmware Intern",
                "start_date": date(2027, 5, 10),
                "end_date": date(2027, 7, 30),
                "status": "Rejected",
            },
        ]

        for req in requests_spec:
            InternshipRequest.objects.get_or_create(
                student=req["student"],
                company_name=req["company_name"],
                position=req["position"],
                defaults={
                    "start_date": req["start_date"],
                    "end_date": req["end_date"],
                    "status": req["status"],
                },
            )

        self.stdout.write(
            self.style.SUCCESS(
                f"Seeded {User.objects.count()} users, "
                f"{StudentProfile.objects.count()} student profiles, and "
                f"{InternshipRequest.objects.count()} internship requests."
            )
        )
