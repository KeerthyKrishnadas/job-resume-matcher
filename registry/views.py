from django.db import transaction, IntegrityError
from django.db.models import Q
from django.db.models.deletion import ProtectedError
from rest_framework import serializers as s
from .models import Student, Enrollment, Assessment


class Result(s.ModelSerializer):
    class Meta:
        model = Assessment
        fields = ("kind","date","score")


class Course(s.ModelSerializer):
    id = s.IntegerField(required=False, min_value=1, max_value=2147483647)
    assessments = Result(many=True, read_only=True)

    class Meta:
        model = Enrollment
        exclude = ("student",)
        validators = []

    def validate(self, data):
        if data["expected"] < data["start"] or (data.get("completed") and data["completed"] < data["start"]):
            raise s.ValidationError("Completion dates cannot precede the start date.")
        if bool(data.get("completed")) != (data["status"] == "Completed"):
            raise s.ValidationError("Enter an actual completion date only for completed courses. Completed courses require this date.")
        data.setdefault("completed",None)
        data.setdefault("category","")
        return data


class DirectoryRow(s.ModelSerializer):
    class Summary(s.ModelSerializer):
        class Meta:
            model = Enrollment
            fields = ("domain","batch","status")

    courses = Summary(many=True)

    class Meta:
        model = Student
        fields = ("id","student_id","name","branch","email","phone","courses")


class Profile(s.ModelSerializer):
    courses = Course(many=True, allow_empty=False, max_length=40)
    student_id = s.RegexField(r"^[A-Za-z0-9][A-Za-z0-9._/-]{1,47}$")
    phone = s.RegexField(r"^\+?[0-9 ()-]{7,24}$")

    class Meta:
        model = Student
        fields = "__all__"
        read_only_fields = ("revision",)

    def validate_phone(self,value):
        if not 7 <= sum(c.isdigit() for c in value) <= 15:
            raise s.ValidationError("Enter 7 to 15 digits.")
        return value

    def validate_student_id(self,value):
        return value.upper()

    def validate_courses(self,values):
        names = set()
        for course in values:
            course["domain"] = " ".join(course["domain"].split())
            key = course["domain"].casefold()
            if key in names:
                raise s.ValidationError("Each domain can appear only once.")
            names.add(key)
        return values


def errors(obj):
    if isinstance(obj,dict):
        return " ".join(k.replace("_"," ") + ": " + errors(v) for k,v in obj.items() if v)
    if isinstance(obj,list):
        return " ".join(errors(v) for v in obj if v)
    return str(obj)


def manage(request,route,respond,fail):
    method = request.method
    students = Student.objects.prefetch_related("courses__assessments")
    if route == "registry" and method == "GET":
        params = request.GET
        query = params.get("q","").strip()[:100]
        filters = {"courses__"+k:params[k] for k in ("domain","batch","status") if params.get(k)}
        if params.get("branch"):
            filters["branch"] = params["branch"]
        rows = Student.objects.prefetch_related("courses").filter(
            Q(name__icontains=query)|Q(student_id__icontains=query),**filters
        ).distinct().order_by("name","pk")
        try:
            offset = max(0,min(int(params.get("offset",0)),10000000))
        except ValueError:
            return fail("Invalid page.")
        options = {k:list(model.objects.order_by(k).values_list(k,flat=True).distinct())
                   for k,model in (("branch",Student),("domain",Enrollment),("batch",Enrollment),("status",Enrollment))}
        return respond(dict(total=students.count(),enrollments=Enrollment.objects.count(),
                            eligible=Enrollment.objects.filter(eligibility="Eligible").count(),
                            count=rows.count(),options=options,rows=DirectoryRow(rows[offset:offset+25],many=True).data))
    key = route.removeprefix("registry/")
    creating = route=="registry"
    if not creating and (not key.isascii() or not key.isdigit() or len(key)>10):
        return fail("Unknown record.",404)
    try:
        with transaction.atomic():
            obj = None if creating else students.select_for_update().get(pk=int(key))
            if obj and method=="GET":
                return respond(Profile(obj).data)
            if not isinstance(request.data,dict):
                return fail("Invalid record.")
            if obj and request.data.get("revision") != obj.revision:
                return fail("Record changed. Reload the student and try again.",409)
            if obj and method=="DELETE":
                obj.delete()
                return respond({"deleted":True})
            if method != ("POST" if creating else "PUT"):
                return fail("Unsupported method.",405)
            serializer = Profile(data=request.data)
            if not serializer.is_valid():
                return fail(errors(serializer.errors))
            fields = serializer.validated_data
            courses = fields.pop("courses")
            existing = {c.pk:c for c in obj.courses.all()} if obj else {}
            ids = [c["id"] for c in courses if "id" in c]
            if len(ids)!=len(set(ids)) or not set(ids)<=existing.keys():
                return fail("Invalid enrollment reference.")
            if creating:
                obj = Student.objects.create(**fields)
            else:
                Student.objects.filter(pk=obj.pk).update(**fields,revision=obj.revision+1)
                obj.courses.exclude(pk__in=ids).delete()
                for pk in ids:
                    Enrollment.objects.filter(pk=pk).update(domain="__editing_"+str(pk)+"_"+str(obj.pk))
            for course in courses:
                pk = course.pop("id",None)
                if pk:
                    Enrollment.objects.filter(pk=pk).update(**course)
                else:
                    Enrollment.objects.create(student=obj,**course)
            return respond(Profile(students.get(pk=obj.pk)).data,201 if creating else 200)
    except Student.DoesNotExist:
        return fail("Student not found.",404)
    except ProtectedError:
        return fail("This record has assessment history and cannot be removed.",409)
    except IntegrityError:
        return fail("Student ID or domain already exists.",409)

