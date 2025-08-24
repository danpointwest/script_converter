import re
import streamlit as st

# Converter function
def athena_to_databricks(athena_sql: str, bronze_schema: str = "bronze") -> str:
    # Extract table name
    table_name_match = re.search(r"CREATE EXTERNAL TABLE\s+`?([a-zA-Z0-9_ ]+)`?", athena_sql, re.IGNORECASE)
    if not table_name_match:
        return "❌ Table name not found."
    table_name = table_name_match.group(1).strip()
    # ✅ Remove backticks and replace spaces with underscores
    table_name = table_name.replace("`", "").replace(" ", "_")

    # Extract column definitions
    columns_block = re.search(r"\((.*?)\)\s*ROW FORMAT", athena_sql, re.DOTALL | re.IGNORECASE)
    if not columns_block:
        return "❌ Columns block not found."
    columns_text = columns_block.group(1)

    # Split into individual column lines
    column_lines = [line.strip().rstrip(",") for line in columns_text.splitlines() if line.strip()]
    
    # Athena → Databricks type mapping
    type_mapping = {
        "string": "STRING",
        "bigint": "BIGINT",
        "double": "DOUBLE",
        "int": "INT",
        "boolean": "BOOLEAN"
    }

    databricks_columns = []
    for col_line in column_lines:
        col_match = re.match(r"`?([^`]+)`?\s+([a-zA-Z0-9_]+)", col_line)
        if col_match:
            col_name = col_match.group(1).strip()
            # ✅ Remove backticks and replace spaces with underscores
            col_name = col_name.replace("`", "").replace(" ", "_")
            col_type = col_match.group(2).lower()
            col_type_mapped = type_mapping.get(col_type, col_type.upper())
            databricks_columns.append(f"  {col_name} {col_type_mapped}")

    # Extract S3 location
    location_match = re.search(r"LOCATION\s+'([^']+)'", athena_sql, re.IGNORECASE)
    s3_location = location_match.group(1) if location_match else None

    # Build Databricks CREATE TABLE DDL
    ddl = f"""CREATE TABLE {bronze_schema}.{table_name} (
{",\n".join(databricks_columns)}
)
USING DELTA;
"""

    # Build COPY INTO if location exists
    if s3_location:
        ddl += f"""
COPY INTO {bronze_schema}.{table_name}
FROM '{s3_location}'
FILEFORMAT = CSV
FORMAT_OPTIONS (
  'header' = 'true',
  'delimiter' = ','
)
COPY_OPTIONS (
  'force' = 'true'
);
"""
    return ddl


# -----------------
# Streamlit UI
# -----------------
st.title("Athena → Databricks Bronze Converter")

athena_input = st.text_area("Paste Athena DDL here:", height=300)

if st.button("Convert to Databricks"):
    if athena_input.strip():
        converted_sql = athena_to_databricks(athena_input)

        st.subheader("Converted Databricks Bronze SQL:")
        st.code(converted_sql, language="sql")

        # Copy button
        st.download_button(
            label="📋 Copy to Clipboard",
            data=converted_sql,
            file_name="databricks_bronze.sql",
            mime="text/plain"
        )
    else:
        st.warning("⚠️ Please paste Athena DDL before converting.")
