import sys
from api import portal
from django.core.management import execute_from_command_line

if __name__ == "__main__":
    if not portal.url and "migrate" in sys.argv:
        sys.exit("Set DATABASE_URL before migrating the online database.")
    execute_from_command_line(sys.argv)
