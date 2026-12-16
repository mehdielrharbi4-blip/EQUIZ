from django.db import migrations


def restrict_new_tables(apps, editor):
    if editor.connection.vendor != "postgresql":
        return
    module = apps.get_model("academics", "Module")
    assignment = apps.get_model("academics", "FastAssignment")
    models = (
        apps.get_model("academics", "AssignmentAttempt"),
        apps.get_model("academics", "BankImport"),
        apps.get_model("academics", "BankQuestion"),
        module._meta.get_field("collaborators").remote_field.through,
        module._meta.get_field("selected_students").remote_field.through,
        assignment._meta.get_field("recipients").remote_field.through,
    )
    with editor.connection.cursor() as cursor:
        cursor.execute("SELECT rolname FROM pg_roles WHERE rolname IN ('anon','authenticated','service_role','equiz_app')")
        roles = {row[0] for row in cursor.fetchall()}
        quote = editor.quote_name
        for model in models:
            table = f"public.{quote(model._meta.db_table)}"
            cursor.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
            cursor.execute(f"REVOKE ALL ON TABLE {table} FROM PUBLIC")
            for role in roles - {"equiz_app"}:
                cursor.execute(f"REVOKE ALL ON TABLE {table} FROM {quote(role)}")
            if "equiz_app" in roles:
                # Django connects as this server-side role, never as a client role.
                cursor.execute(f"GRANT SELECT, INSERT, UPDATE, DELETE ON TABLE {table} TO equiz_app")
                cursor.execute(f"CREATE POLICY equiz_backend_only ON {table} TO equiz_app USING (true) WITH CHECK (true)")
            cursor.execute("""SELECT n.nspname, s.relname FROM pg_class s JOIN pg_namespace n ON n.oid=s.relnamespace
                WHERE s.oid=pg_get_serial_sequence(%s,%s)::regclass""", [table, model._meta.pk.column])
            sequence = cursor.fetchone()
            if sequence:
                seq = ".".join(quote(part) for part in sequence)
                cursor.execute(f"REVOKE ALL ON SEQUENCE {seq} FROM PUBLIC")
                for role in roles - {"equiz_app"}:
                    cursor.execute(f"REVOKE ALL ON SEQUENCE {seq} FROM {quote(role)}")
                if "equiz_app" in roles:
                    cursor.execute(f"GRANT USAGE, SELECT ON SEQUENCE {seq} TO equiz_app")


class Migration(migrations.Migration):
    dependencies = [("academics", "0016_assignment_snapshots")]
    operations = [migrations.RunPython(restrict_new_tables)]
