## Import system utilities and PySpark DataFrame APIs
import sys  # Read command-line arguments passed to the Spark job
from pyspark.sql import SparkSession  # Entry point for Spark SQL and DataFrame operations
from pyspark.sql.functions import col, when  # Column expressions for data quality rules

## Validate that the target BigQuery dataset.table argument was provided
if len(sys.argv) != 2:
    print("Usage: customer_dq.py [bq_dataset_table]")
    sys.exit(-1)

bq_dataset_table = sys.argv[1]  # Target BigQuery table (customer_data_clean.valid_customers)

## Configure project ID and Cloud Storage URI paths for source data and the DLQ
bq_project = "qwiklabs-gcp-01-7e6c436191ef"
gcs_source_path = f"gs://{bq_project}-main-bucket/source/customer_contacts_1000.csv"
gcs_dlq_path = f"gs://{bq_project}-dlq-bucket/errors/"

## Initialize the SparkSession for the batch workload
spark = SparkSession.builder.appName("Customer DQ Check").getOrCreate()

## Read the raw CSV file from Cloud Storage using the header row and inferred column types
df = spark.read.option("header", "true").option("inferSchema", "true").csv(gcs_source_path)

## Define data quality rules: non-null customer ID and regex-validated email format
dq_rule_id = col("id").isNotNull()
email_regex = r"^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$"
dq_rule_email = col("email").isNotNull().__and__(col("email").rlike(email_regex))

## Tag each record in a single pass with dq_passed, then split into clean and error DataFrames
df_with_dq = df.withColumn("dq_passed", when(dq_rule_id.__and__(dq_rule_email), True).otherwise(False))
clean_df = df_with_dq.filter(col("dq_passed") == True).drop("dq_passed")
error_df = df_with_dq.filter(col("dq_passed") == False).drop("dq_passed")

## Stage intermediate Parquet/Avro files in the main bucket and load clean_df into BigQuery
temp_gcs_bucket_name = f"{bq_project}-main-bucket"



clean_df.write \
    .format("bigquery") \
    .option("table", bq_dataset_table) \
    .option("temporaryGcsBucket", temp_gcs_bucket_name) \
    .option("project", bq_project) \
    .mode("overwrite") \
    .save()

## Coalesce invalid rows into a single CSV file with headers in the Cloud Storage DLQ bucket
error_df.repartition(1).write \
    .option("header", "true") \
    .mode("overwrite") \
    .csv(gcs_dlq_path)

## Gracefully stop the SparkSession and release executor resources
spark.stop()