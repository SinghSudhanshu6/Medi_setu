import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('casesheet', '0001_initial'),
    ]

    operations = [
        migrations.AddField(
            model_name='casesheet',
            name='content_language',
            field=models.CharField(
                default='en', max_length=5,
                help_text='Language the patient actually entered chief_complaint/symptoms/etc. in.',
            ),
        ),
        migrations.CreateModel(
            name='CaseSheetTranslation',
            fields=[
                ('id', models.AutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('language', models.CharField(max_length=5)),
                ('chief_complaint', models.CharField(blank=True, max_length=255)),
                ('symptoms', models.TextField(blank=True)),
                ('duration', models.CharField(blank=True, max_length=100)),
                ('allergies', models.TextField(blank=True)),
                ('current_medications', models.TextField(blank=True)),
                ('past_history', models.TextField(blank=True)),
                ('lifestyle', models.TextField(blank=True)),
                ('source_updated_at', models.DateTimeField(blank=True, null=True)),
                ('generated_at', models.DateTimeField(auto_now=True)),
                ('casesheet', models.ForeignKey(
                    on_delete=django.db.models.deletion.CASCADE,
                    related_name='translations', to='casesheet.casesheet',
                )),
            ],
            options={
                'unique_together': {('casesheet', 'language')},
            },
        ),
    ]
