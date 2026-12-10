from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('documents', '0001_initial'),
    ]

    operations = [
        migrations.AddField(
            model_name='patientdocument',
            name='title',
            field=models.CharField(
                blank=True, max_length=150,
                help_text="Optional name for this document, e.g. 'Blood test — March 2024'. "
                          "Falls back to the document type if left blank.",
            ),
        ),
    ]
