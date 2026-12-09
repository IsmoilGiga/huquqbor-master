from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("app", "0001_initial")]
    operations = [
        migrations.AlterField(model_name="payment", name="provider",
            field=models.CharField(max_length=10, default="octo", choices=[
                ("octo", "OCTO"), ("payme", "Payme"), ("click", "Click"),
                ("uzum", "Uzum"), ("sandbox", "Sinov (sandbox)")]))
    ]
