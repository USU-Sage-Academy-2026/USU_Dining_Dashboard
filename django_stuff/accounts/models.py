from django.db import models
from django.conf import settings

class Restaurant(models.Model):
    restaurant_id = models.AutoField(db_column='Restaurant_ID', primary_key=True)  # Field name made lowercase.
    restaurant = models.TextField(db_column='Restaurant', blank=True, null=True)  # Field name made lowercase.

    class Meta:
        managed = False
        db_table = 'Restaurant'

class OrderMethod(models.Model):
    order_id = models.IntegerField(db_column='Order_ID', primary_key=True)  # Field name made lowercase.
    order_type = models.TextField(db_column='Order_Type', blank=True, null=True)  # Field name made lowercase.

    class Meta:
        managed = False
        db_table = 'Order_Method'

class Hour(models.Model):
    hour = models.IntegerField(db_column='Hour', primary_key=True)  # Field name made lowercase.
    hour_interval = models.TimeField(db_column='Hour_Interval', blank=True, null=True)  # Field name made lowercase.

    class Meta:
        managed = False
        db_table = 'Hour'

class Quarter(models.Model):
    quarter_id = models.IntegerField(db_column='Quarter_ID', primary_key=True)  # Field name made lowercase.
    quarter = models.TextField(db_column='Quarter', blank=True, null=True)  # Field name made lowercase. This field type is a guess.

    class Meta:
        managed = False
        db_table = 'Quarter'

class Combined_Orders(models.Model):
    period_id = models.AutoField(db_column='Period_ID', primary_key=True)
    restaurant = models.ForeignKey('Restaurant', models.DO_NOTHING, db_column='Restaurant_ID', blank=True, null=True)  # Field namemade lowercase.
    order_method = models.ForeignKey('OrderMethod', models.DO_NOTHING, db_column='Order_Method', blank=True, null=True)  # Field name made lowercase.
    date = models.DateField(db_column='Date', blank=True, null=True)  # Field name made lowercase.
    time_period_hour = models.ForeignKey(Hour, models.DO_NOTHING,db_column='Time_Period_Hour', blank=True, null=True)  # Field name made lowercase.
    time_period_quarter = models.ForeignKey('Quarter', models.DO_NOTHING, db_column='Time_Period_Quarter', blank=True, null=True)  # Field name made lowercase.
    number_of_orders = models.IntegerField(db_column='Number_Of_Orders', blank=True, null=True)  # Field name made lowercase.
    low_bump = models.DecimalField(db_column='Low_Bump', max_digits=6, decimal_places=2, blank=True, null=True)  # Field name made lowercase.
    high_bump = models.DecimalField(db_column='High_Bump', max_digits=6, decimal_places=2, blank=True, null=True)  # Field name made lowercase.
    avg_no_items = models.DecimalField(db_column='Avg_No_Items', max_digits=6, decimal_places=2, blank=True, null=True)  # Field name made lowercase.
    avg_bump_time = models.DecimalField(db_column='Avg_Bump_Time', max_digits=6, decimal_places=2, blank=True, null=True)  # Field name 
    import_record = models.ForeignKey('Imports',models.DO_NOTHING,db_column='Import_ID',blank=True,null=True)


    class Meta:
        managed = False
        db_table = 'Combined_Orders'



class Imports(models.Model):
    import_id = models.AutoField(
        db_column='Import_ID', primary_key=True
    )
    file_name = models.CharField(
        db_column='File_Name', max_length=255
    )
    uploaded_at = models.DateTimeField(
        db_column='Uploaded_At', auto_now_add=True
    )
    row_count = models.IntegerField(
        db_column='Row_Count', default=0
    )
    file_hash = models.CharField(
        db_column='File_Hash', max_length=64, null=True
    )
    status = models.CharField(
        db_column='Status', max_length=20, default='Pending'
    )
    deleted_at = models.DateTimeField(
        db_column='Deleted_At', null=True, blank=True
    )
    
    user = models.ForeignKey(
    settings.AUTH_USER_MODEL,
    models.PROTECT,
    db_column='User_ID',
    blank=True,
    null=True
)

    class Meta:
        managed = False
        db_table = 'Imports'