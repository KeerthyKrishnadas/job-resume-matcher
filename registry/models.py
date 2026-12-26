from django.db import models


class Student(models.Model):
    student_id = models.CharField(max_length=48, unique=True)
    name = models.CharField(max_length=100)
    email = models.EmailField()
    phone = models.CharField(max_length=25)
    branch = models.CharField(max_length=80, db_index=True)
    revision = models.PositiveIntegerField(default=1)


class Enrollment(models.Model):
    student = models.ForeignKey(Student, related_name="courses", on_delete=models.CASCADE)
    domain = models.CharField(max_length=100)
    batch = models.CharField(max_length=60)
    start = models.DateField()
    expected = models.DateField()
    completed = models.DateField(null=True, blank=True)
    status = models.CharField(max_length=20, choices=[(s,s) for s in ("Active","On hold","Completed","Withdrawn")])
    coordinator = models.CharField(max_length=100)
    trainer = models.CharField(max_length=160)
    category = models.CharField(max_length=1, choices=[(s,s) for s in "ABC"], blank=True)
    eligibility = models.CharField(max_length=20, choices=[(s,s) for s in ("Pending","Eligible","Ineligible")])

    class Meta:
        unique_together = ("student","domain")


class Assessment(models.Model):
    course = models.ForeignKey(Enrollment, related_name="assessments", on_delete=models.PROTECT)
    kind = models.CharField(max_length=40)
    date = models.DateField()
    score = models.DecimalField(max_digits=5, decimal_places=2)

