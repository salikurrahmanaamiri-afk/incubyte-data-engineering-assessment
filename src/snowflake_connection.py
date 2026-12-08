"""
Snowflake connection management.
Credentials are loaded from environment variables.
"""

import os

import snowflake.connector
from dotenv import load_dotenv


def get_snowflake_connection():

    load_dotenv()

    required_variables = [
        "SNOWFLAKE_ACCOUNT",
        "SNOWFLAKE_USER",
        "SNOWFLAKE_WAREHOUSE",
        "SNOWFLAKE_DATABASE",
    ]

    missing = [
        variable
        for variable in required_variables
        if not os.getenv(variable)
    ]

    if missing:
        raise ValueError(
            f"Missing environment variables: {missing}"
        )

    connection_config = {
        "account": os.getenv("SNOWFLAKE_ACCOUNT"),
        "user": os.getenv("SNOWFLAKE_USER"),
        "warehouse": os.getenv("SNOWFLAKE_WAREHOUSE"),
        "database": os.getenv("SNOWFLAKE_DATABASE"),
        "schema": os.getenv("SNOWFLAKE_SCHEMA","RAW")
    }

    password = os.getenv("SNOWFLAKE_PASSWORD")
    role = os.getenv("SNOWFLAKE_ROLE")

    if password:
        connection_config["password"] = password
    else:
        connection_config["authenticator"] = "externalbrowser"

    if role:
        connection_config["role"] = role

    connection_config["autocommit"] = False
    return snowflake.connector.connect(**connection_config)
