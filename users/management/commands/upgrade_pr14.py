from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError
from django.db import connection, transaction
from django.db.migrations.loader import MigrationLoader
from django.db.migrations.recorder import MigrationRecorder


class Command(BaseCommand):
    help = "Подключает модель ПР14 к существующей базе ПР11 и применяет миграции."

    def handle(self, *args, **options):
        initial = ("users", "0001_initial")
        recorder = MigrationRecorder(connection)
        with transaction.atomic():
            applied = recorder.applied_migrations()
            if initial not in applied and ("admin", "0001_initial") in applied:
                self.adopt_auth_tables(initial, recorder, applied)

        call_command("migrate", interactive=False, verbosity=options["verbosity"])

    def adopt_auth_tables(self, initial, recorder, applied):
        if ("auth", "0012_alter_user_first_name_max_length") not in applied:
            raise CommandError("Сначала обновите базу всеми миграциями версии ПР11.")

        loader = MigrationLoader(connection)
        previous_user = loader.project_state([initial]).apps.get_model("users", "User")
        models = [previous_user, *(
            field.remote_field.through for field in previous_user._meta.many_to_many
        )]
        with connection.cursor() as cursor:
            tables = connection.introspection.table_names(cursor)
            for model in models:
                table = model._meta.db_table
                if table not in tables:
                    raise CommandError(f"В базе ПР11 отсутствует таблица {table}.")
                columns = {
                    column.name for column in
                    connection.introspection.get_table_description(cursor, table)
                }
                expected = {field.column for field in model._meta.local_fields}
                if columns != expected:
                    raise CommandError(
                        f"Схема таблицы {table} отличается от базы ПР11."
                    )

        # auth.User уже создал те же таблицы. Сохраняем их и все ссылки на них.
        recorder.record_applied(*initial)
        loader.check_consistent_history(connection)
        self.stdout.write("Подключены существующие таблицы пользователей Django.")
