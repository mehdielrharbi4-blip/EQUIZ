from django.core.management.base import BaseCommand, CommandError
from django.db import connection, transaction
import os

class Command(BaseCommand):
    help='Read-only production guard; never changes PostgreSQL.'
    def handle(self,**options):
        if os.environ.get('SUPABASE_URL','').rstrip('/')!='https://iltbddstadjeokiglvyw.supabase.co':
            raise CommandError('Unexpected Supabase project')
        with transaction.atomic(),connection.cursor() as c:
            c.execute('SET TRANSACTION READ ONLY')
            c.execute('SHOW transaction_read_only')
            if c.fetchone()[0]!='on':raise CommandError('Read-only guard failed')
            c.execute("""SELECT current_user,has_table_privilege(current_user,'public.promotion','DELETE'),
                has_column_privilege(current_user,'public.promotion','date_archivage','UPDATE'),
                (SELECT relrowsecurity FROM pg_class WHERE oid='public.promotion'::regclass),
                (SELECT count(*) FROM pg_policies WHERE schemaname='public' AND tablename='promotion' AND policyname IN ('equiz_final_promotion_delete','equiz_final_promotion_delete_guard','equiz_final_promotion_archive','equiz_final_promotion_archive_guard'))""")
            row=c.fetchone()
            if tuple(row)!=('equiz_app',True,True,True,4):
                raise CommandError('Promotion permissions not verified. Run AUTORISER_PROMOTIONS.sql in Supabase SQL Editor; no deployment done.')
            c.execute("SELECT has_table_privilege(current_user,'public.academics_fastassignment','DELETE'), has_table_privilege(current_user,'public.academics_fastassignmentsubmission','DELETE')")
            if c.fetchone()!=(True,True):raise CommandError('Assignment deletion permissions not verified; no deployment done.')
            c.execute("SELECT name FROM public.django_migrations WHERE app='academics'")
            if not {'0010_fastscope_fastquestion','0011_fast_private_access','0012_fastscope_targets','0013_fast_assignments'} <= {x[0] for x in c.fetchall()}:
                raise CommandError('Missing production migrations')
        self.stdout.write('PRODUCTION_PREFLIGHT_OK (read only)')
