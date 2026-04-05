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

    #Query the database to verify number of rows, EPastore 04/04/2026
    # print(con.sql(f"""
    #     SELECT COUNT(*) FROM manhattan_property_sales;
    # """))

    # #Query the database to explore columns, EPastore 04/04/2026
    # print(con.sql(f"""
    #     SELECT * FROM manhattan_property_sales;
    # """))

    # #Calculate the price_per_sqft column
    # print(con.sql(f"""
    #     SELECT 
    #         NEIGHBORHOOD, 
    #         ADDRESS, 
    #         ZIP_CODE, 
    #         BUILDING_CLASS, 
    #         SQUARE_FEET, 
    #         ROUND(SALE_PRICE/SQUARE_FEET,0) AS PRICE_PER_SQFT,
    #         SALE_PRICE,
    #         ROUND(SQUARE_FEET * (SALE_PRICE/SQUARE_FEET)) AS MARKET_VALUE 
    #     FROM manhattan_property_sales;
    # """)) 

    # Calculate the average PRICE_PER_SQFT for properties with SALE_PRICE = 0 using a window function.
    # Window functions compute a value across a set of rows related to the current row (a "partition"),
    # without collapsing the result into a single row the way GROUP BY does.
    #
    # Strategy (EPastore 04/05/2026):
    #   Step 1 — CTE 'base': compute RAW_PRICE_PER_SQFT for every property.
    #            Properties with SALE_PRICE = 0 get NULL so the window avg ignores them.
    #   Step 2 — CTE 'windowed': apply AVG(...) OVER (PARTITION BY ZIP_CODE, BUILDING_CLASS).
    #            This slides a "window" over every row that shares the same zip code AND
    #            building class, and returns their average RAW_PRICE_PER_SQFT.
    #            Because AVG ignores NULLs, zero-sale rows do not corrupt the average.
    #   Step 3 — Final SELECT: for rows where SALE_PRICE = 0, substitute the window average
    #            as PRICE_PER_SQFT; otherwise use the directly calculated value.
    print(con.sql(f"""
        SELECT COUNT(ADDRESS)
        FROM (
            -- Step 1: compute raw price per sqft; NULL for zero-sale rows so window avg ignores them
            WITH base AS (
                SELECT
                    NEIGHBORHOOD,
                    ADDRESS,
                    ZIP_CODE,
                    BUILDING_CLASS,
                    SQUARE_FEET,
                    SALE_PRICE,
                    CASE
                        WHEN SALE_PRICE > 0 AND SQUARE_FEET > 0
                        THEN ROUND(SALE_PRICE / SQUARE_FEET, 0)
                        ELSE NULL                          -- zero-sale: exclude from window avg
                    END AS RAW_PRICE_PER_SQFT
                FROM manhattan_property_sales
            ),

            -- Step 2: window function — average RAW_PRICE_PER_SQFT across rows that share
            --         the same ZIP_CODE and BUILDING_CLASS (the "partition").
            --         This reflects local market conditions: properties in the same zip code
            --         with the same building class are the most relevant price comparables.
            --         AVG() automatically skips NULL values, so zero-sale rows don't
            --         corrupt the average used to estimate them.
            windowed AS (
                SELECT
                    *,
                    ROUND(
                        AVG(RAW_PRICE_PER_SQFT) OVER (
                            PARTITION BY ZIP_CODE, BUILDING_CLASS  -- peer group: same zip + building class
                        ),
                    0) AS AVG_PRICE_PER_SQFT_WINDOW
                FROM base
            )

            -- Step 3: final output — substitute the window estimate for zero-sale rows
            SELECT
                NEIGHBORHOOD,
                ADDRESS,
                ZIP_CODE,
                BUILDING_CLASS,
                SQUARE_FEET,
                -- For SALE_PRICE = 0: use the peer-group window average as the estimated value
                CASE
                    WHEN SALE_PRICE = 0 THEN AVG_PRICE_PER_SQFT_WINDOW
                    ELSE RAW_PRICE_PER_SQFT
                END AS PRICE_PER_SQFT,
                SALE_PRICE,
                -- MARKET_VALUE = estimated price per sqft × square footage
                ROUND(
                    SQUARE_FEET * CASE
                        WHEN SALE_PRICE = 0 THEN AVG_PRICE_PER_SQFT_WINDOW
                        ELSE RAW_PRICE_PER_SQFT
                    END,
                0) AS MARKET_VALUE
            FROM windowed
        ) AS results
        WHERE 
            MARKET_VALUE > 15000000;
    """))

if __name__ == "__main__":
    main()