from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('accounts', '0001_initial'),
    ]

    operations = [
        migrations.AlterField(
            model_name='user',
            name='preferred_language',
            field=models.CharField(
                choices=[('en', 'English'), ('hi', 'Hindi'), ('mr', 'Marathi'), ('bn', 'Bengali')],
                default='en',
                help_text='Drives multilingual UI + read-aloud consent screen for low-literacy users.',
                max_length=5,
            ),
        ),
    ]
