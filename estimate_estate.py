import duckdb
import os

def get_from_db(in_file,table_name):
    #Configure connection, EPastore 04/02/2026
    SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
    CSV_FILE = os.path.join(SCRIPT_DIR, in_file)
    TABLE_NAME = table_name
    DB_PATH = os.path.join(SCRIPT_DIR,"my_database.duckdb")

    #Connect to database, EPastore 04/02/2026
    con = duckdb.connect(DB_PATH)

    #Load data into database and close connection, EPastore 04/02/2026\
    con.sql(f"""
        CREATE OR REPLACE TABLE {TABLE_NAME} AS
        SELECT *
        FROM read_csv('{CSV_FILE}')
            """)

    con.close()

def main():
    #Create table in database, EPastore 04/02/2026
    get_from_db("manhattan_property_sales.csv","manhattan_property_sales")

    #Connect to the database, EPastore 04/02/2026
    con = duckdb.connect(os.path.join(os.path.dirname(os.path.abspath(__file__)),"my_database.duckdb"))

    #Query the database to verify number of rows
    print(con.sql(f"""
        SELECT COUNT(*) FROM manhattan_property_sales;
    """))

    #Query the database to explore columns
    print(con.sql(f"""
        SELECT * FROM manhattan_property_sales;
    """))

    #Calculate the price_per_sqft column
    print(con.sql(f"""
        SELECT 
            NEIGHBORHOOD, 
            ADDRESS, 
            ZIP_CODE, 
            BUILDING_CLASS, 
            SQUARE_FEET, 
            ROUND(SALE_PRICE/SQUARE_FEET,0) AS PRICE_PER_SQFT,
            SALE_PRICE,
            ROUND(SQUARE_FEET * (SALE_PRICE/SQUARE_FEET)) AS MARKET_VALUE 
        FROM manhattan_property_sales;
    """)) 

    #Calculate the average price_per_sqft from previous values in same building class and sqft   

    #Query the database to find count of properties with estimated value over 15 million USD


if __name__ == "__main__":
    main()