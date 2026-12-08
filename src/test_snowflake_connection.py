from src.snowflake_connection import get_snowflake_connection


def main():

    connection = None

    try:
        connection = get_snowflake_connection()

        cursor = connection.cursor()

        cursor.execute("""
            SELECT
                CURRENT_DATABASE(),
                CURRENT_SCHEMA(),
                CURRENT_WAREHOUSE(),
                CURRENT_ROLE()
        """)

        result = cursor.fetchone()

        print("Snowflake connection successful!")
        print("Database:", result[0])
        print("Schema:", result[1])
        print("Warehouse:", result[2])
        print("Role:", result[3])

        cursor.close()

    except Exception as error:
        print("Snowflake connection failed:", error)
        raise

    finally:
        if connection:
            connection.close()


if __name__ == "__main__":
    main()
