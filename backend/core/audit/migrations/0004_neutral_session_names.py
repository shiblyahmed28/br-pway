from django.db import migrations


class Migration(migrations.Migration):
    dependencies = [("audit", "0003_auditlog_audit_org_at_idx")]
    operations = [
        migrations.RenameField("loginevent", "keycloak_event_id", "event_id"),
        migrations.RenameField("loginevent", "keycloak_session_id", "session_key"),
        migrations.RenameField("apisession", "keycloak_session_id", "session_key"),
    ]
