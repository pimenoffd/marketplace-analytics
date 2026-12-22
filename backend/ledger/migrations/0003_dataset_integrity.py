from django.db import migrations

SQL = """
CREATE FUNCTION ledger_check_dataset() RETURNS trigger AS $$
BEGIN
    IF TG_TABLE_NAME = 'listing' THEN
      IF        (SELECT dataset_id FROM account WHERE id=NEW.account_id) <>
       (SELECT dataset_id FROM product WHERE id=NEW.product_id) THEN
        RAISE EXCEPTION 'listing dataset mismatch' USING ERRCODE='23514';
      END IF;
    ELSIF TG_TABLE_NAME = 'batch' THEN
      IF        (SELECT dataset_id FROM product WHERE id=NEW.product_id) <>
       (SELECT dataset_id FROM warehouse WHERE id=NEW.warehouse_id) THEN
        RAISE EXCEPTION 'batch dataset mismatch' USING ERRCODE='23514';
      END IF;
    ELSIF TG_TABLE_NAME = 'sale' THEN
      IF        (SELECT a.dataset_id FROM listing l JOIN account a ON a.id=l.account_id WHERE l.id=NEW.listing_id) <>
       (SELECT dataset_id FROM warehouse WHERE id=NEW.warehouse_id) THEN
        RAISE EXCEPTION 'sale dataset mismatch' USING ERRCODE='23514';
      END IF;
    ELSIF TG_TABLE_NAME = 'allocation' THEN
      IF NOT EXISTS (
       SELECT 1 FROM sale s JOIN listing l ON l.id=s.listing_id
       JOIN batch b ON b.id=NEW.batch_id
       WHERE s.id=NEW.sale_id AND b.product_id=l.product_id AND b.warehouse_id=s.warehouse_id
    ) THEN
        RAISE EXCEPTION 'allocation product or warehouse mismatch' USING ERRCODE='23514';
      END IF;
    END IF;
    RETURN NEW;
END; $$ LANGUAGE plpgsql;
CREATE TRIGGER listing_dataset BEFORE INSERT OR UPDATE ON listing FOR EACH ROW EXECUTE FUNCTION ledger_check_dataset();
CREATE TRIGGER batch_dataset BEFORE INSERT OR UPDATE ON batch FOR EACH ROW EXECUTE FUNCTION ledger_check_dataset();
CREATE TRIGGER sale_dataset BEFORE INSERT OR UPDATE ON sale FOR EACH ROW EXECUTE FUNCTION ledger_check_dataset();
CREATE TRIGGER allocation_dataset BEFORE INSERT OR UPDATE ON allocation FOR EACH ROW EXECUTE FUNCTION ledger_check_dataset();
"""
REVERSE = """
DROP TRIGGER allocation_dataset ON allocation;
DROP TRIGGER sale_dataset ON sale;
DROP TRIGGER batch_dataset ON batch;
DROP TRIGGER listing_dataset ON listing;
DROP FUNCTION ledger_check_dataset();
"""


class Migration(migrations.Migration):
    dependencies = [("ledger", "0002_listing_listing_valid_interval_and_more")]
    operations = [migrations.RunSQL(SQL, REVERSE)]
